"""Le lecteur dit exactement ce que dit le moteur de référence, réplique par réplique."""
import json
import random
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.story import check as checks
from tools.story import titans as titan
from tools.story.desk import Desk
from tools.story.dungeons import here, visit
from tools.story.engine import VOIES, State, Story
from tools.story.explore import closing_weeks, world_at
from tools.story.missions import Board
from tools.story.page import SOURCES, build, payload
from tools.story.ruins import explore, notebook

DATA = checks.load()
CLOSING = closing_weeks(DATA["choices"], DATA["events"])
RUNS = 24
LATE = max(len(row["outcomes"]) for row in DATA["choices"].values())  # autant de retardataires que d'issues : chaque fin d'un vote est lue par quelqu'un
FRIENDS = ("toi", "ami 1", "ami 2", "ami 3")  # les mêmes à chaque fois : le lecteur se joue seul, son équipe a vécu la même année
NODE = shutil.which("node")


def ids(rows):
    return ",".join(x["id"] for x in rows)


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def quests_per_player():
    """Quêtes d'une personne fidèle à son camp, puis d'une personne qui en change : elle fait aussi l'accueil du nouveau."""
    exclusive = checks.branches(DATA["scripts"])
    loyal = sum(not s["when"] for s in DATA["scripts"].values()) + len(exclusive)
    return loyal, loyal + checks.caught_up(DATA["scripts"])


class Player:
    """Joue une année au hasard avec le moteur de référence, et note tout ce qui s'affiche."""

    def __init__(self, seed):
        self.dice = random.Random(seed)
        self.picks, self.out, self.heard, self.honors = [], [], (set(), set()), set()
        self.voie, self.seed = VOIES[seed % 3], f"graine d'essai {seed}"
        self.results, self.late = self.dice.choice(checks.histories(DATA["choices"])), seed < LATE
        if self.late:
            self.results = {c: row["outcomes"][seed % len(row["outcomes"])]["id"] for c, row in DATA["choices"].items()}
        ruins = self.dice.sample(sorted(DATA["ruins"]), len(DATA["ruins"]))
        self.finds = [ruins[week:week + 1] for week in range(52)]

    def pick(self):
        self.picks.append(self.dice.randrange(12))
        return self.picks[-1]

    def ready(self, story, state, world):
        """Quêtes à jouer maintenant. Qui est en retard ne prend la quête d'un vote qu'une fois la ville décidée."""
        return [q for q in story.available(state, world) if not (self.late and story.polls[q]) or story.chronicle(q, world)]

    def status(self, state):
        return f'{state.gold} {len(state.items)} {state.lean} {",".join(sorted(state.flags))} {compact([list(x) for x in state.contributions])}'

    def year(self):
        story, tables = Story(DATA["quests"], DATA["scripts"]), Board(DATA["missions"], DATA["meetings"], DATA["mission_rules"], DATA["choices"], self.seed)
        state, desk, found, note = State(voie=self.voie, level=60), Desk(tables), set(), self.out.append
        for week in range(1, 53):
            world = world_at(self.results, CLOSING, week)
            while quests := self.ready(story, state, world):
                quest_id = quests[0]
                state = story.start(state, quest_id, world)
                while quest_id not in state.done:
                    step, options, option = story.step(state, quest_id), story.options(state, quest_id, world), None
                    if options:
                        option = options[self.pick() % len(options)]["id"]
                    note(f'{week} {quest_id} {step["id"]} {ids(story.lines(state, quest_id, world))} {ids(options)} {option or ""}')
                    for count in range(step["count"]):
                        state = story.report(state, quest_id, step["id"], option, world, count, DATA["quests"][quest_id]["group_min"])
                note(f"{self.status(state)} {story.journal(state, quest_id, world)}")
            if week >= DATA["mission_rules"]["opens_week"]:
                desk = desk.open(world)
                board = desk.boards[week]
                note(compact(board))
                for mission_id in board:
                    mission = DATA["missions"][mission_id]
                    refused = bool(tables.refusal(mission_id, state, desk.log("toi"), world, board, mission["party"]))
                    note(f'{mission_id} {"true" if refused else "false"}')
                    if refused or self.pick() % 3 == 0:
                        continue
                    team = FRIENDS[:mission["party"]]
                    offer, desk = tables.offer(mission_id, state, desk.log("toi"), world), desk.start(mission_id, team, dict.fromkeys(team, state))
                    scene = {**DATA["missions"], **DATA["meetings"]}[desk.running("toi")[0].scene]
                    answer = scene["answers"][self.pick() % 2]
                    note(f'{ids(offer)} {scene["id"]} {ids(here(answer["reply"], state, world))} {ids(here(mission["done"], state, world))}')
                    for count in range(mission["count"]):
                        desk = desk.advance(mission_id, team, count)
                    desk, after = desk.finish(mission_id, dict.fromkeys(team, answer["id"]), dict.fromkeys(team, state))
                    state = after["toi"]
                note(self.status(state))
            for name, dungeon in DATA["dungeons"].items():
                if week < dungeon["opens_week"] or not state.done & set(dungeon["story_quests"]):
                    continue
                told, (boss,) = visit(dungeon, state, world), here(dungeon["bosses"], state, world)
                rooms = ",".join(f'{r["id"]}:{ids(here(r["dialogue"], state, world))}' for r in here(dungeon["rooms"], state, world))
                phases = ",".join(ids(here(boss[p], state, world)) for p in ("enter", "half", "end"))
                note(f'{name} {told["echo"]} {rooms} {told["boss"]} {phases} {told["secret"]}')
            for name in self.finds[week - 1]:
                found.add(name)
                note("|".join(explore(DATA["ruins"][name], state)["sense"]))
            note("".join("1" if page else "0" for page in notebook(DATA, found, state.done).values()))
            self.titans(state, world)
        return self

    def titans(self, state, world):
        """Fiches, marches et croisements de la semaine, avec deux personnes sur la passerelle."""
        titans = dict(sorted(DATA["titans"].items(), key=lambda row: row[1]["order"]))
        self.out.append(" ".join(titan.walkers(titans, world)))
        for name, row in titans.items():
            self.out.append(f'{name} {compact(titan.card(row, state.done, DATA["titan_rules"], world))} {titan.walk(row, world)["text"]}')
        for name, crossing in DATA["crossings"].items():
            for at in crossing["titans"] if crossing["meet"] == "trace" else (None,):
                told = titan.scene(crossing, world, self.heard, at)
                self.out.append(f'{name} {at or ""} {told["id"] if told else ""}')
                who = self.pick() % 4 if told else 0
                for i, heard in enumerate(self.heard):
                    if who >> i & 1:
                        heard.add(titan.key(crossing, told))
            earned = [titan.honor(crossing, world, heard) for heard in self.heard]
            self.honors.update(filter(None, earned))
            self.out.append("|".join(h or "" for h in earned))


class Lecteur(unittest.TestCase):
    page = payload(DATA)

    @unittest.skipUnless(NODE, "Node.js absent")
    def test_les_deux_moteurs_racontent_la_meme_annee(self):
        players = [Player(n).year() for n in range(RUNS)]
        runs = [{"voie": p.voie, "results": p.results, "picks": p.picks, "seed": p.seed, "finds": p.finds, "late": p.late} for p in players]
        done = subprocess.run([NODE, str(Path(__file__).with_name("replay.js"))], input=json.dumps({"data": self.page, "runs": runs}),
                              capture_output=True, text=True, encoding="utf-8", check=False, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)
        for player, trace in zip(players, json.loads(done.stdout), strict=True):
            for mine, theirs in zip(player.out, trace):
                self.assertEqual(mine, theirs, player.voie)
            self.assertEqual(len(player.out), len(trace))
        # L'essai ne vaut que s'il passe partout : quelqu'un a suivi deux villes jusqu'à leur dernière scène,
        # et chaque issue de chaque vote a été racontée à quelqu'un qui arrivait après.
        self.assertTrue(set().union(*(p.honors for p in players)))
        told = "\n".join(line for p in players if p.late for line in p.out)
        for choice in DATA["choices"].values():
            for note in DATA["scripts"][choice["ballot"]["quest_id"]]["summary_after"]:
                self.assertEqual(note["text"] in told, "outcome" in (note["when"] or {}), note["text"])

    @unittest.skipUnless(NODE, "Node.js absent")
    def test_une_annee_se_joue_clic_par_clic(self):
        """Une année par voie avec les vrais boutons : chaque écran a un titre, des mots partout, et aucune donnée brute."""
        (loyal, changed), starts = quests_per_player(), []
        with tempfile.TemporaryDirectory() as folder:
            build(Path(folder))
            runs = [subprocess.Popen([NODE, str(Path(__file__).with_name("click.js"))], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     text=True, encoding="utf-8") for _ in VOIES]
            for voie, run in enumerate(runs):
                run.stdin.write(json.dumps({"folder": folder, "voie": voie}))
                run.stdin.close()
            for run in runs:
                run.stdin = None  # déjà fermé : communicate() n'a plus qu'à lire
                out, err = run.communicate(timeout=120)
                self.assertEqual(run.returncode, 0, err[-2000:])
                year = json.loads(out)
                self.assertIn(year["facts"]["quêtes finies"], (loyal, changed))
                self.assertEqual(year["facts"]["ruines lues"], len(DATA["ruins"]))
                self.assertTrue(year["titles"])
                starts += year["starts"]
                self.assertEqual(year["jumps"], [c["weeks"][0] for c in list(DATA["chapters"].values())[1:]] + [52])

        # Cinq héros, trois guides : les quinze départs, sans en oublier un.
        heroes, guides = DATA["classes"].values(), [v["hero_name"] for v in DATA["voies"].values()]
        self.assertEqual(sorted(starts), sorted(f"{hero}, {guide}" for hero in heroes for guide in guides))

    def test_chaque_condition_a_une_explication(self):
        def walk(value):
            if isinstance(value, dict):
                if "when" in value:
                    self.assertTrue(self.page["why"][compact(value["when"])])
                for v in value.values():
                    walk(v)
            elif isinstance(value, list):
                for v in value:
                    walk(v)
        walk([self.page[k] for k in ("quests", "missions", "meetings", "dungeons", "ruins", "crossings")])

    def test_la_page_ne_montre_que_du_texte(self):
        # Les données ne passent jamais par du HTML, et la page n'appelle aucun service ni aucun stockage.
        code = "".join(p.read_text(encoding="utf-8") for p in SOURCES.glob("*.js"))
        for path in SOURCES.glob("*.*"):
            sites = set(re.findall(r"(?:https?:)?//[\w.-]+\.[a-z]{2,}", path.read_text(encoding="utf-8")))
            self.assertLessEqual(sites, {"http://www.w3.org"}, path.name)  # l'espace de noms des dessins SVG, jamais appelé
        for word in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "fetch(", "XMLHttpRequest", "localStorage", "sessionStorage", "indexedDB"):
            self.assertNotIn(word, code)

    def test_la_page_se_construit(self):
        with tempfile.TemporaryDirectory() as folder:
            index = build(Path(folder)).read_text(encoding="utf-8")
            for name in re.findall(r'(?:src|href)="([^"]+)"', index):
                self.assertTrue((Path(folder) / name).stat().st_size, name)
            fonts = set(re.findall(r"url\(([^)]+)\)", (Path(folder) / "style.css").read_text(encoding="utf-8")))
            self.assertEqual({Path(folder) / name for name in fonts}, set(Path(folder, "polices").glob("*.woff2")))
            self.assertEqual({p.name for p in Path(folder, "polices").glob("*.txt")}, {"OFL-Alegreya.txt", "OFL-AlegreyaSans.txt"})


if __name__ == "__main__":
    unittest.main()
