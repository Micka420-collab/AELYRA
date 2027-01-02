"""Lance plusieurs recherches archive.org en parallele, enregistrements sans perte seulement."""
import concurrent.futures as cf, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from ia_cherche import cherche
SANS = 'NOT description:(traffic OR cars OR airplane OR plane OR motorway OR highway OR music OR train)'
Q = {
 'feuilles': '(title:(leaves OR foliage OR poplar OR aspen OR birch OR beech OR "wind in trees" OR "wind in the trees" OR feuilles OR feuillage OR blätter OR laub) OR description:("leaves rustling" OR "rustling leaves" OR "wind in the leaves" OR "wind in the trees" OR "vent dans les arbres" OR "vent dans les feuilles" OR "blätterrauschen")) AND NOT description:(birds OR bird OR oiseaux OR vögel)',
 'ruisseau': '(title:(brook OR creek OR stream OR ruisseau OR bach OR rivulet OR torrent OR canal OR levada OR spring OR source) OR description:(brook OR "small stream" OR "little stream" OR ruisseau OR "gurgling" OR "trickling" OR trickle OR levada OR "irrigation")) AND NOT description:(birds OR bird OR birdsong OR oiseaux OR vögel OR frogs OR waterfall)',
 'gouttes': '(title:(drips OR drip OR dripping OR drops OR gouttes OR tropfen OR cave OR grotte OR höhle OR cueva OR gruta OR cellar OR cistern OR mine) OR description:(dripping OR "water drops" OR "drops of water" OR "gouttes")) AND description:(cave OR grotte OR höhle OR cueva OR gruta OR tunnel OR cistern OR mine OR cellar OR underground OR gallery OR well)',
 'vent': '(title:(wind OR vent OR viento OR sturm OR storm OR gale OR tempête OR blizzard) AND (description:(howling OR whistling OR gale OR ridge OR summit OR crête OR peak OR mast OR rigging OR ropes OR rope OR halyard OR wires OR cable OR fence OR tower OR mountain OR sifflement)))  AND NOT description:(birds OR rain OR pluie OR thunder)',
 'feu': '(title:(fire OR fireplace OR campfire OR bonfire OR feu OR feuer OR lagerfeuer OR kamin OR stove OR embers OR hogar OR fogata) OR description:("crackling fire" OR "wood fire" OR campfire OR fireplace OR embers)) AND NOT title:(alarm OR brigade OR truck OR station OR toad OR toads OR tower)',
 'insectes': '(title:(crickets OR cicadas OR insects OR grillons OR grillen OR katydids OR insectes OR "night ambience") OR description:(crickets OR grillons OR katydids OR grillen)) AND (title:(night OR nuit OR nacht OR midnight OR noche) OR description:(night OR nuit OR nacht OR midnight OR noche)) AND NOT description:(birds OR frogs OR frog OR dogs OR owl OR toads)',
 'foule': '(title:(crowd OR market OR foule OR marché OR markt OR mercado OR bazaar OR souk OR pub OR tavern OR bar OR restaurant OR café OR cafe OR foyer OR canteen OR banquet OR hall) OR description:("crowd" OR brouhaha OR murmur OR chatter OR "voices" OR stimmengewirr)) AND description:(people OR crowd OR voices OR chatter OR murmur OR brouhaha OR stimmen OR talking OR visitors OR guests)',
 'craquements': '(title:(creak OR creaking OR creaks OR creaky OR mooring OR rope OR ropes OR squeak OR squeaking OR knarren OR grincement OR craquement OR pontoon OR jetty) OR description:(creaking OR creaks OR creaky OR "mooring ropes" OR squeaking OR groaning OR knarrt OR grince)) AND description:(wood OR wooden OR rope OR ropes OR boat OR boats OR door OR gate OR floor OR stairs OR holz OR bois OR ship OR mast OR tree)',
}
def un(k):
    r = cherche(f'collection:radio-aporee-maps AND format:WAVE AND {Q[k]} AND {SANS}', 60)
    return k, r
with cf.ThreadPoolExecutor(4) as ex:
    res = dict(ex.map(un, Q))
pathlib.Path(sys.argv[1]).write_text(json.dumps(res, ensure_ascii=False), encoding='utf-8')
for k, r in res.items(): print(k, r['numFound'])
