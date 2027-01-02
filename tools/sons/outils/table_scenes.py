"""La table « scène, son » : vérifie chaque ligne contre les sons rangés et contre les textes des scènes, puis la met en page.

Usage : python -I table_scenes.py <table.json> <racine> <sortie> [staging.json]

racine : le dossier qui contient « sons/ » et « musique/ ». Écrit <sortie>.json, pour le moteur, avec chaque motif
remplacé par ses fichiers, et <sortie>.md, pour les gens. staging.json est le livret des scènes : chaque légende entre
crochets doit s'y trouver une seule fois, au même repère, et aucune ne doit manquer à la table.
Rien n'est écrit tant qu'une ligne est fausse.
"""
import fnmatch, functools, json, pathlib, sys

QUI = {'bruits': 'bruits', 'musique': 'fil de la musique', 'comédiens': 'comédiens', 'rien': 'rien, exprès'}
MODES = ('une fois', 'au hasard', 'en boucle', 'dans l’ordre', 'en couches', 'réponse de lieu')

def trouver(racine, motif):
    """Les fichiers d'un motif, sans jamais sortir de la racine ; seul le nom du fichier peut porter des étoiles."""
    q = pathlib.PurePosixPath(motif)
    if q.is_absolute() or '..' in q.parts or any(c in str(q.parent) for c in '*?['): raise ValueError(f'chemin refusé : {motif}')
    d = racine / q.parent
    return sorted(f'{q.parent}/{f.name}' for f in d.iterdir() if f.suffix == '.wav' and fnmatch.fnmatchcase(f.name, q.name)) if d.is_dir() else []

@functools.lru_cache(None)
def durees(racine, dossier):
    """Durée de chaque son d'un dossier, d'après son catalogue ; rien si le dossier n'en a pas."""
    c = racine / dossier / 'catalogue.json'
    return {s['fichier']: s.get('duree_s') for s in json.loads(c.read_text(encoding='utf-8'))['sons']} if c.is_file() else {}

def legendes(livret):
    """Chaque son écrit dans le livret : (scène, repère, légende), ce que l'on entend, et le titre de la scène."""
    return [((r['id'], b.get('at') or b.get('cue'), b.get('caption')), b.get('hear') or '', r['title']) for r in livret['records'] for b in r['beats'] if b.get('hear') or b.get('caption')]

def dresser(table, racine, livret=None):
    """Rend (table complétée, fautes)."""
    fautes, T, L = [], [], legendes(livret) if livret else []; dit, titres = {c: h for c, h, _ in L}, {c[0]: t for c, _, t in L}
    for l in table:
        ou = f"ligne {l['n']}"; c = (l['scene'], l['repere'], l['legende']); J = []
        if l['qui'] not in QUI: fautes.append(f"{ou} : on ne sait pas qui fournit ({l['qui']})")
        if (l['qui'] == 'bruits') != bool(l['jouer']): fautes.append(f'{ou} : des sons annoncés mais aucun donné, ou l’inverse')
        for j in l['jouer']:
            F = trouver(racine, j['sons'])
            if not F: fautes.append(f"{ou} : aucun fichier pour {j['sons']}")
            if j['mode'] not in MODES: fautes.append(f"{ou} : façon de jouer inconnue ({j['mode']})")
            J.append({**j, 'fichiers': F, 'duree_s': [durees(racine, str(pathlib.PurePosixPath(f).parent)).get(pathlib.PurePosixPath(f).name) for f in F]})
        if livret and c not in dit: fautes.append(f"{ou} : le livret n’a pas « {l['legende']} » à {l['scene']}, {l['repere']}")
        T.append({**l, 'jouer': J, **({'titre': titres.get(l['scene'], ''), 'on_entend': dit.get(c, '')} if livret else {})})
    cles = [(l['scene'], l['repere'], l['legende']) for l in table]
    fautes += [f'deux lignes pour {c}' for c in sorted({c for c in cles if cles.count(c) > 1})] + [f'le livret a {c}, la table non' for c, *_ in L if c not in cles]
    return T, fautes

def en_page(T):
    """La table pour les gens, scène par scène."""
    m, scene = ['# Quel son, dans quelle scène', '', 'Les chemins partent du dossier du projet. `*` : plusieurs fichiers ; au hasard, sans jamais répéter le dernier.', ''], None
    for l in T:
        if l['scene'] != scene: scene = l['scene']; m += [f"## {l.get('titre') or scene}", '', f'`{scene}`', '']
        m += [f"**{l['n']}. {l['legende']}**, à `{l['repere']}`" + (f" : {l['on_entend']}" if l.get('on_entend') else ''), '']
        for j in l['jouer']:
            d = [x for x in j['duree_s'] if x]; n = len(j['fichiers']); m.append(f"- `{j['sons']}` ({f'{n} fichiers, ' if n > 1 else ''}{j['mode']}{f', {max(d):.1f} s'.replace('.', ',') if d else ''})" + (f" : {j['note']}" if j.get('note') else ''))
        if not l['jouer']: m.append(f"- {QUI[l['qui']][0].upper() + QUI[l['qui']][1:]}")
        m += ([f"- {l['note']}"] if l.get('note') else []) + ['']
    return '\n'.join(m).rstrip() + '\n'

def main():
    table, racine, sortie = [pathlib.Path(a) for a in sys.argv[1:4]]; livret = json.loads(pathlib.Path(sys.argv[4]).read_text(encoding='utf-8')) if len(sys.argv) > 4 else None
    T, fautes = dresser(json.loads(table.read_text(encoding='utf-8')), racine, livret)
    if fautes: sys.exit('\n'.join(['rien n’est écrit :'] + fautes))
    sortie.with_suffix('.json').write_text(json.dumps(T, ensure_ascii=False, indent=1), encoding='utf-8'); sortie.with_suffix('.md').write_text(en_page(T), encoding='utf-8')
    print(len(T), 'lignes,', sum(len(j['fichiers']) for l in T for j in l['jouer']), 'fichiers cités,', len({f for l in T for j in l['jouer'] for f in j['fichiers']}), 'différents')

if __name__ == '__main__': main()
