"""Une partie d'essai pour le journal, jouée par le moteur de quêtes de référence.

Chaque moment donne les lignes du journal qui changent, au format de `read_quest` (native/interface/journal.cpp).
Aucune règle n'est réécrite ici : l'état vient de tools/story/engine.py, qui sert aussi d'oracle aux tests.
"""
from tools.story.data import DATA, load_scripts, read, table
from tools.story.engine import STORY_ONLY, State, Story, World, matches

LABEL = {"talk": "discussion", "choice": "choix fait"}


def tokens(text, words):
    for key, value in words.items():
        text = text.replace("{" + key + "}", value)
    return text


class Book:
    """Vue du journal pour un état donné : ce que StoryBook::journal rendra dans native/story."""

    def __init__(self):
        self.story = Story(table("quests"), load_scripts())
        self.words = read(DATA / "lexicon.json")["tokens"]
        self.order = {q: i for i, q in enumerate(self.story.scripts)}
        loot = {r["id"]: r["full_loot"] for r in read(DATA.parent / "world_rules.json")["zones"]}
        self.loot = {z: loot[row["risk"]] for z, row in table("zones").items()}

    def row(self, state, world, quest_id, ended, places):
        story, quest, script = self.story, self.story.quests[quest_id], self.story.scripts[quest_id]
        progress, reason = state.progress(quest_id), None
        if quest_id in state.done:
            status = "done"
        elif progress:
            voies = (script["when"] or {}).get("voie")
            status = "paused" if voies and state.voie not in voies else "active"
            reason = "Quête en pause : elle appartient à une autre voie" if status == "paused" else None
        else:
            reason = story.refusal(state, quest_id, world)
            status = "refused" if reason else "open"
        if status == "refused":
            return {"id": quest_id, "title": tokens(quest["title"], self.words), "tab": script["journal"], "state": status}
        seen = [s for s in script["steps"] if matches(s["when"], state, world)]
        at = len(seen) if status == "done" else next((i for i, s in enumerate(seen) if progress and s["id"] == progress.step), 0)
        # L'état ne garde ni le trajet, ni la voie et la conviction d'alors : ce qui en dépendait ne se devine pas après coup.
        steps = [{"text": tokens(s["objective"], self.words), "done": True} for s in seen[:at] if not s.get("journal_hidden") and not {"voie", "lean"} & set(s["when"] or ())]
        now = seen[at] if at < len(seen) else None
        if now:
            step = {"text": tokens(now["objective"], self.words)}
            if now["count"] > 1:
                step |= {"goal": now["count"], "count": progress.count if progress else 0}
            steps.append(step)
        # Parmi les quêtes qui s'excluent, une seule paie : les autres se jouent pour leur histoire, et le disent avant de commencer.
        paid, rewards = story.paid(state, quest_id), list(quest["reward_items"])
        lost = [v for v in script["reward_variants"] if status == "done" and "voie" in (v["when"] or ())]
        for variant in script["reward_variants"]:
            if variant not in lost and matches(variant["when"], state, world):
                rewards += variant["items"]
        if not paid:
            rewards, reason = [], reason or (STORY_ONLY if status != "done" else None)
        where = now or seen[-1]
        out = {"id": quest_id, "title": tokens(quest["title"], self.words), "tab": script["journal"], "state": status,
               "text": tokens(story.journal(state, quest_id, world), self.words), "zone": where["zone_id"],
               "npc": (now or {}).get("npc_id") or quest["npc_id"], "steps": steps,
               "rewards": [{"item": i, "count": rewards.count(i)} for i in dict.fromkeys(rewards)],
               "gold": quest["reward_gold"] * paid, "level": quest["min_level"], "group": quest["group_min"],
               "order": ended.get(quest_id, self.order[quest_id]), "risk": bool(now) and (now["risk_notice"] or self.loot[now["zone_id"]])}
        if lost or (status == "done" and not paid):
            out["unsure"] = True
        if reason:
            out["reason"] = reason
        spot = places(where["zone_id"], where["npc_id"] or where["id"])
        if spot:
            out["at"] = spot
        return out

    def rows(self, state, world, ended, places):
        return {q: self.row(state, world, q, ended, places) for q in self.story.scripts}


def play(voie="Yin", together=5, places=lambda zone, who: None, watch=lambda state, world, rows: None):
    """Joue toute l'histoire, plusieurs quêtes de front. Rend l'état de départ et la suite des moments. `watch` voit chaque état."""
    book = Book()
    story, choices = book.story, table("server_choices")
    outcomes, ended, moments = {}, {}, []
    state, world = State(voie=voie, level=60), World()
    before = book.rows(state, world, ended, places)
    start = list(before.values())

    def note(quest_id, what):
        nonlocal before
        after = book.rows(state, world, ended, places)
        changed = [r for q, r in after.items() if r != before[q]]
        changed.sort(key=lambda r: r["id"] != quest_id)            # la quête concernée en premier
        moments.append({"fait": f"{after[quest_id]['title']} — {what}", "quetes": changed})
        before = after
        watch(state, world, after)

    turn = 0
    while True:
        ready = story.available(state, world)
        active = [q for q, _ in state.active]
        fresh = next((q for q in ready if story.scripts[q]["journal"] == "main"), None) or (ready[0] if ready else None)
        if fresh and (len(active) < together or story.scripts[fresh]["journal"] == "main"):
            state = story.start(state, fresh, world)
            note(fresh, "commencée")
            continue
        if not active:
            late = next((c for c in choices if c not in outcomes), None)
            if late is None:
                break
            outcomes[late] = choices[late]["outcomes"][0]["id"]     # la ville tranche quand plus rien n'avance
            world = World(outcomes=tuple(sorted(outcomes.items())))
            continue
        quest_id = active[turn % len(active)]
        turn += 1
        step = story.step(state, quest_id)
        options = story.options(state, quest_id, world) if step["options"] else []
        option = options[turn % len(options)]["id"] if options else None
        state = story.report(state, quest_id, step["id"], option, world, state.progress(quest_id).count, story.quests[quest_id]["group_min"])
        if quest_id in state.done:
            ended[quest_id] = len(ended) + 1000
        note(quest_id, "terminée" if quest_id in state.done else LABEL.get(step["kind"], "étape franchie"))
    return start, moments, state
