"""Écoute automatique : reconnaît ce qu'on entend, demi-seconde par demi-seconde.

Usage : python oreille.py <sortie.json> <fichier audio>...

S'appuie sur YAMNet (Google, 521 classes AudioSet). Rend, par famille de sons,
la note maximale de chaque fenêtre de 0,96 s, prise tous les 0,48 s. C'est une
mesure, pas une écoute : elle sert à trier et à trouver les passages propres.
"""
import json, pathlib, subprocess, sys, zipfile
import numpy as np
from ai_edge_litert.interpreter import Interpreter
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from chemins import MODELES

MODELE = MODELES / 'yamnet/yamnet.tflite'
CADENCE, FENETRE, PAS = 16000, 15600, 7680

FAMILLES = {
    'oiseau': ['Bird', 'Bird vocalization, bird call, bird song', 'Chirp, tweet', 'Squawk', 'Pigeon, dove', 'Coo', 'Crow', 'Caw',
               'Owl', 'Hoot', 'Bird flight, flapping wings', 'Chicken, rooster', 'Cluck', 'Crowing, cock-a-doodle-doo', 'Duck', 'Quack',
               'Goose', 'Honk', 'Turkey', 'Gobble', 'Fowl'],
    'animal': ['Dog', 'Bark', 'Yip', 'Howl', 'Bow-wow', 'Growling', 'Whimper (dog)', 'Cat', 'Meow', 'Sheep', 'Bleat', 'Goat', 'Cattle, bovinae',
               'Moo', 'Cowbell', 'Pig', 'Oink', 'Horse', 'Neigh, whinny', 'Frog', 'Croak'],
    'moteur': ['Vehicle', 'Motor vehicle (road)', 'Car', 'Car passing by', 'Vehicle horn, car horn, honking', 'Truck', 'Bus', 'Motorcycle',
               'Traffic noise, roadway noise', 'Rail transport', 'Train', 'Train horn', 'Railroad car, train wagon', 'Subway, metro, underground',
               'Aircraft', 'Aircraft engine', 'Jet engine', 'Propeller, airscrew', 'Helicopter', 'Fixed-wing aircraft, airplane', 'Engine',
               'Light engine (high frequency)', 'Medium engine (mid frequency)', 'Heavy engine (low frequency)', 'Idling',
               'Accelerating, revving, vroom', 'Motorboat, speedboat', 'Ship', 'Lawn mower', 'Chainsaw', 'Air conditioning', 'Mechanical fan',
               'Power tool', 'Drill', 'Vacuum cleaner', 'Emergency vehicle', 'Siren'],
    'parole': ['Speech', 'Child speech, kid speaking', 'Conversation', 'Narration, monologue', 'Speech synthesizer', 'Shout', 'Yell', 'Whispering',
               'Laughter', 'Baby laughter', 'Giggle', 'Chuckle, chortle', 'Children shouting', 'Screaming'],
    'foule': ['Crowd', 'Hubbub, speech noise, speech babble', 'Chatter', 'Cheering', 'Applause', 'Children playing', 'Clapping'],
    'musique': ['Music', 'Musical instrument', 'Singing', 'Song', 'Guitar', 'Drum', 'Percussion', 'Flute', 'Accordion', 'Choir', 'Background music',
                'Theme music', 'Pop music', 'Folk music', 'Radio', 'Television'],
    'cloche': ['Bell', 'Church bell', 'Jingle bell', 'Bicycle bell', 'Chime', 'Wind chime'],
    'bip': ['Beep, bleep', 'Alarm', 'Telephone', 'Ringtone', 'Telephone bell ringing', 'Buzzer', 'Smoke detector, smoke alarm', 'Reversing beeps',
            'Camera', 'Computer keyboard', 'Typing', 'Cash register'],
    'pas': ['Walk, footsteps', 'Run', 'Shuffle'],
    'insecte': ['Insect', 'Cricket', 'Mosquito', 'Fly, housefly', 'Buzz', 'Bee, wasp, etc.'],
    'eau': ['Water', 'Stream', 'Trickle, dribble', 'Drip', 'Raindrop', 'Rain', 'Rain on surface', 'Gurgling', 'Waterfall', 'Liquid', 'Pour',
            'Splash, splatter', 'Waves, surf', 'Ocean', 'Water tap, faucet', 'Fill (with liquid)'],
    'vent': ['Wind', 'Rustling leaves', 'Wind noise (microphone)', 'Rustle'],
    'feu': ['Fire', 'Crackle'],
    'orage': ['Thunderstorm', 'Thunder'],
    'metal': ['Hammer', 'Clang', 'Ding', 'Tools', 'Chink, clink', 'Coin (dropping)', 'Keys jangling', 'Sawing', 'Filing (rasp)'],
    'bois': ['Wood', 'Chop', 'Splinter', 'Crack', 'Creak', 'Squeak', 'Door', 'Cupboard open or close', 'Drawer open or close', 'Tap', 'Knock', 'Thump, thud'],
    'silence': ['Silence'],
}


def decoder(chemin):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-i', str(chemin), '-map', 'a:0', '-ac', '1', '-ar', str(CADENCE), '-f', 'f32le', '-'],
                       capture_output=True)
    if r.returncode or not r.stdout:
        raise RuntimeError(r.stderr.decode(errors='replace')[:200] or 'aucun son')
    return np.frombuffer(r.stdout, np.float32)


class Oreille:
    def __init__(self, fils=1):
        with zipfile.ZipFile(MODELE) as z:
            self.classes = z.read('yamnet_label_list.txt').decode().splitlines()
        self.i = Interpreter(model_path=str(MODELE), num_threads=fils); self.i.allocate_tensors()
        self.e, self.s = self.i.get_input_details()[0], self.i.get_output_details()[0]
        rang = {c: n for n, c in enumerate(self.classes)}
        self.familles = {k: [rang[c] for c in v if c in rang] for k, v in FAMILLES.items()}
        self.absentes = [c for v in FAMILLES.values() for c in v if c not in rang]

    def notes(self, x, niveler=True):
        """Notes brutes [fenêtre, classe]. Le niveau est ramené vers -20 dBFS : les prises douces sont sinon jugées silencieuses."""
        if niveler:
            rms = float(np.sqrt(np.mean(x ** 2))) or 1e-9
            x = np.clip(x * min(10 ** (-20 / 20) / rms, 300), -1, 1)
        if len(x) < FENETRE:
            x = np.pad(x, (0, FENETRE - len(x)))
        r = []
        for d in range(0, len(x) - FENETRE + 1, PAS):
            self.i.set_tensor(self.e['index'], x[d:d + FENETRE].reshape(self.e['shape']).astype(np.float32))
            self.i.invoke()
            r.append(self.i.get_tensor(self.s['index']).reshape(-1).copy())
        return np.array(r)

    def par_famille(self, n):
        return {k: n[:, v].max(axis=1) for k, v in self.familles.items()}


if __name__ == '__main__':
    o = Oreille()
    if o.absentes:
        print('classes inconnues :', o.absentes)
    sortie = {}
    for f in sys.argv[2:]:
        x = decoder(f); n = o.notes(x)
        fam = o.par_famille(n); haut = np.argsort(-n.mean(axis=0))[:6]
        sortie[f] = {'duree': len(x) / CADENCE, 'familles': {k: np.round(v, 3).tolist() for k, v in fam.items()},
                     'dominantes': [(o.classes[i], round(float(n[:, i].mean()), 3)) for i in haut]}
    pathlib.Path(sys.argv[1]).write_text(json.dumps(sortie), encoding='utf-8')
    print(len(sortie), 'fichiers écoutés')
