"""Oréa | Maison Sauge 07. Une séance sur le PC de développement : ouvre l'éditeur de la copie de travail, importe, capture, referme.

    python -X utf8 seance.py libre | ouvrir | attendre [s] | api | etape NOM [NOM …] | faire "python" | fichier x.py | bilan | fermer

Se lance depuis un clone du dépôt posé dans Sauge07-kit, à côté du dossier kit/ produit par fabrique.py. Un seul éditeur à la fois :
demander d'abord la place (docs/production/MAISON_SAUGE_07.md). L_Quai n'est jamais enregistrée, et la fermeture le vérifie."""
import hashlib, json, shutil, socket, subprocess, sys, time
from pathlib import Path

ICI = Path(__file__).resolve().parent
LOT = ICI.parents[3]                                                # Sauge07-kit/depot/tools/orea_01/sauge07
PROJETS = Path.home() / 'projects'
PROJET = PROJETS / 'AelyraOrea-Claude'
CARTE = PROJET / 'Content/Orea/L_Quai.umap'
MOTEUR = Path.home() / 'Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe'
ETAT = LOT / 'seance.json'
KIT = LOT / 'kit'
PORT = 8002
sys.path.insert(0, str(PROJETS / 'AelyraOrea-Claude-outils'))
import exec_unreal
import mcp_unreal

PRELUDE = f'''
import sys, json, importlib
if r"{ICI}" not in sys.path: sys.path.insert(0, r"{ICI}")
import unreal as u
'''


def empreinte(f): return hashlib.sha256(f.read_bytes()).hexdigest()
def etat(): return json.loads(ETAT.read_text('utf-8')) if ETAT.exists() else {}


def en_cours():
    r = subprocess.run(['tasklist', '/fo', 'csv', '/nh'], capture_output=True, text=True, errors='replace').stdout
    noms = ('unrealeditor', 'unrealbuildtool', 'cl.exe', 'link.exe', 'shadercompileworker', 'crashreportclient')
    return [l for l in r.splitlines() if l.lower().lstrip('"').startswith(noms)]


def libre():
    l = en_cours()
    print('occupé' if l else 'libre', *l[:4], sep='\n')
    print('disque libre', shutil.disk_usage('C:/').free // 2**30, 'Go')
    return not l


def ouvrir():
    if not libre(): raise SystemExit('le PC est pris')
    p = subprocess.Popen([str(MOTEUR), str(PROJET / 'AelyraOrea.uproject'), '-ModelContextProtocolStartServer', f'-ModelContextProtocolPort={PORT}', '-NoSplash', '-NoAutoSave'],
                         creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP, close_fds=True)
    ETAT.write_text(json.dumps({'pid': p.pid, 'carte': empreinte(CARTE)}), 'utf-8')
    print('éditeur', p.pid)


def faire(source, silence=False):
    mcp_unreal.PORT = PORT
    mcp_unreal.ouvrir()
    err, t = exec_unreal.executer(PRELUDE + source)
    if not silence:
        print('ERREUR' if err else 'OK'); print(t[-6000:])
    return not err


def attendre(limite=50.):
    fin = time.time() + limite
    while time.time() < fin:
        try:
            with socket.create_connection(('127.0.0.1', PORT), 2): pass
            if faire('u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world().get_path_name()'): return
        except OSError: pass
        time.sleep(2)
    print('pas encore prêt')


def etape(*noms):
    """Une étape de l'import. Le module est relu à chaque fois ; la série en cours reste tenue par l'éditeur."""
    return faire(f'''
import unreal_maison as _m
_m = importlib.reload(_m)
SERIE = _m.main(r"{KIT}", {tuple(noms)!r})
u.maison_serie = SERIE
json.dumps({{k: v for k, v in _m.bilan.items() if k != "etapes"}}, ensure_ascii=False)[:3000] + " | " + " | ".join(_m.bilan["etapes"][-6:])
''')


def api():
    """Chaque nom du moteur cité par nos deux scripts existe-t-il dans cet Unreal ? À passer avant le premier import."""
    return faire(f'dossier = r"{ICI}"\n' + '''
import ast
manque = set()
for f in ("unreal_maison.py", "unreal_matieres.py"):
    for n in ast.walk(ast.parse(open(dossier + "/" + f, encoding="utf-8").read())):
        chaine, x = [], n
        while isinstance(x, ast.Attribute):
            chaine.append(x.attr); x = x.value
        if chaine and isinstance(x, ast.Name) and x.id == "u":
            o = u
            for i, a in enumerate(chaine[::-1][:2]):
                if not hasattr(o, a):
                    manque.add(f + " " + ".".join(chaine[::-1][:i + 1])); break
                o = getattr(o, a)
"absents : " + (", ".join(sorted(manque)) or "aucun")
''')


def bilan():
    f = PROJET / 'Saved/Sauge07/bilan.json'
    print(f.read_text('utf-8')[-5000:] if f.exists() else 'pas de bilan')


def fermer():
    """Ferme sans rien enregistrer. Refuse si l'éditeur n'est pas celui de cette séance, ou si un seul paquet hors de notre dossier attend d'être enregistré.

    Le contrôle passe avant le changement de carte : changer de carte jette sans question ce qui n'est pas enregistré."""
    pid = etat().get('pid')
    if not any(f'"{pid}"' in l for l in en_cours()): raise SystemExit("cet éditeur n'a pas été ouvert par cette séance")
    ok = faire('''
if "AelyraOrea-Claude" not in u.Paths.convert_relative_path_to_full(u.Paths.project_dir()): raise RuntimeError("Mauvais projet")
if u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor(): raise RuntimeError("Partie en cours")
L = u.EditorLoadingAndSavingUtils
sales = [p.get_name() for p in (*L.get_dirty_map_packages(), *L.get_dirty_content_packages())]
if [s for s in sales if not s.startswith("/Game/Orea/Maisons/Sauge07/")]: raise RuntimeError("Non enregistré : " + ", ".join(sales))
if u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world().get_path_name().startswith("/Game/Orea/Maisons/Sauge07/"): L.load_map("/Game/Orea/L_Quai")
u.get_default_object(u.load_class(None, "/Script/UnrealEd.EditorPerformanceSettings")).set_editor_property("bThrottleCPUWhenNotForeground", True)
"prêt à fermer, paquets d'essai non enregistrés : " + ", ".join(sales)
''')
    if not ok: raise SystemExit(1)
    try: exec_unreal.executer('import unreal as u\nu.SystemLibrary.quit_editor()')
    except Exception as e: print('coupé par la fermeture :', type(e).__name__)
    fin = time.time() + 40
    while en_cours() and time.time() < fin: time.sleep(1)
    print('fermé' if not en_cours() else 'encore ouvert', '| L_Quai identique :', empreinte(CARTE) == etat()['carte'])


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    quoi, *a = sys.argv[1:]
    if quoi == 'attendre': attendre(*map(float, a))
    elif quoi == 'faire': sys.exit(not faire(a[0]))
    elif quoi == 'fichier': sys.exit(not faire(Path(a[0]).read_text('utf-8')))
    elif quoi == 'etape': sys.exit(not etape(*a))
    else: {'libre': libre, 'ouvrir': ouvrir, 'api': api, 'bilan': bilan, 'fermer': fermer}[quoi]()
