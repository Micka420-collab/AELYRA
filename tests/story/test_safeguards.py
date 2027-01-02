"""Un essai par défaut trouvé à la relecture : chacun échoue si le défaut revient."""
import copy
import unittest
from dataclasses import replace
from unittest import mock

from tools.story import check as checks
from tools.story.data import StoryError
from tools.story.engine import Progress, State, Story, World, matches, resolve_choice
from tools.story.explore import closing_weeks, week_of, world_at
from tools.story.check import branches, histories
from tools.story.missions import DESERTED, EXAMPLE, SEED_BYTES, Board
from tools.story.render import SHARED, Reader, calendar, dungeon_booklet

from .test_story import DATA, LATE, STORY, Erreurs, play, step


def at(quest_id, step_id, count=0, **who):
    """Une personne arrêtée sur cette étape."""
    return State(**{"voie": "Kwang", "level": 60} | who, active=((quest_id, Progress(step_id, count)),))


class Calendrier(unittest.TestCase):
    def test_chaque_jour_de_l_annee_a_sa_semaine(self):
        weeks = [week_of(day) for day in range(1, 367)]
        self.assertEqual((weeks[0], weeks[6], weeks[7], weeks[363], weeks[364], weeks[365]), (1, 1, 2, 52, 52, 52))
        self.assertEqual(weeks, sorted(weeks))
        self.assertEqual({World(week=w).week for w in weeks}, set(range(1, 53)))
        for day in (0, -1, 367, True, 1.5, "7", None):
            with self.subTest(day=day), self.assertRaisesRegex(StoryError, "Jour hors de l'année"):
                week_of(day)


class ErreursDeCalendrier(Erreurs):
    def test_un_vote_ne_se_saute_jamais(self):
        for choice in DATA["choices"].values():
            event = choice["event_id"]
            with self.subTest(event):
                self.broken(lambda d: d["events"][event].update(activation="calendar_or_skip_if_arc_not_ready", fallback="archive_after_arc_activation"),
                            f'{choice["id"]} : un vote ne se saute jamais')
        self.each([
            (lambda d: d["events"]["e_14"].update(fallback="archive_after_arc_activation"), "e_14 : activation inconnue, ou sans son recours"),
            (lambda d: d["events"]["e_01"].update(activation="quand_on_veut"), "e_01 : activation inconnue"),
            (lambda d: d["events"]["e_14"].update(quest_ids=[]), "ne cite pas la quête du vote"),
        ])


class ErreursDeRecompense(Erreurs):
    def test_une_recompense_reste_dans_ses_bornes(self):
        self.each([
            (lambda d: d["quests"]["q_bell"].update(reward_gold=5000), "q_bell : 5000 or, le chapitre en donne 60 au plus"),
            (lambda d: d["quests"]["q_bell"]["reward_items"].append("rebirth_seal"), "q_bell : rebirth_seal est trop rare"),
            (lambda d: d["quests"]["q_bell"].update(reward_items=["jade_shard"] * 50), "q_bell : trop d'objets"),
            (lambda d: d["quests"]["q_bell"].update(reward_items=["jade_shard"] * 3), "q_bell : trop d'objets, ou trop de fois le même"),
            (lambda d: d["items"]["travel_cloak"].update(rarity="rare"), "travel_cloak, l'équipement d'une quête reste ordinaire"),
            (lambda d: step(d, "q_bell", 1).update(count=300), "q_bell : plus de 13 fois la même action"),
        ])

    def test_un_niveau_reste_dans_la_fourchette_de_son_chapitre(self):
        self.each([
            (lambda d: d["quests"]["q_bell"].update(min_level=9), "q_bell : niveau 9 hors de la fourchette 1 à 3"),
            (lambda d: d["chapters"]["ch3_storm_of_oaths"].pop("level_exceptions"), "q_raid : niveau 20 hors de la fourchette 5 à 6"),
            (lambda d: d["chapters"]["ch3_storm_of_oaths"]["level_exceptions"].update(q_raid=""), "exception de niveau sans quête ou sans raison"),
            (lambda d: d["chapters"]["ch1_still_night"].update(level_exceptions={"q_bell": "pour voir"}), "q_bell .* ou exception inutile"),
            (lambda d: d["chapters"]["ch8_what_we_remember"].update(levels=[15, 22]), "aucune quête n'atteint une borne"),
        ])


class Actions(unittest.TestCase):
    """Un message ne vaut qu'une fois, pour l'action qu'il nomme, et un effort ne se paie qu'une fois."""

    def refused(self, reason, state, quest_id, step_id, option=None, world=LATE, count=0, party=1):
        with self.assertRaises(StoryError) as caught:
            STORY.report(state, quest_id, step_id, option, world, count, party)
        self.assertEqual(str(caught.exception), reason)

    def test_une_action_rejouee_ou_devancee_ne_compte_pas(self):
        late = "Action déjà comptée ou pas encore attendue"
        once = STORY.report(at("q_under_orea", "ash_guards"), "q_under_orea", "ash_guards", count=0)
        self.assertEqual(once.progress("q_under_orea"), Progress("ash_guards", 1))
        for count in (0, 2, -1, True, "1", 1.0, None):
            with self.subTest(count=count):
                self.refused(late, once, "q_under_orea", "ash_guards", count=count)
        twice = STORY.report(once, "q_under_orea", "ash_guards", count=1)
        last = STORY.report(twice, "q_under_orea", "ash_guards", count=2)
        self.assertEqual(last.progress("q_under_orea"), Progress("estran"))
        self.refused("Étape déjà franchie ou pas encore atteinte", last, "q_under_orea", "ash_guards", count=2)
        self.refused(late, last, "q_under_orea", "estran", "leave_estran", count=3)

    def test_un_combat_de_raid_demande_l_equipe_annoncee(self):
        for quest_id, step_id, after in (("q_raid", "keeper", "return_names"), ("q_heart", "keeper", "casket")):
            state = at(quest_id, step_id)
            for party in (0, 1, 3, True, "4", 4.0, None):
                with self.subTest(quest_id, party=party):
                    self.refused("Équipe trop petite", state, quest_id, step_id, party=party)
            for party in (4, 8):
                self.assertEqual(STORY.report(state, quest_id, step_id, party=party).progress(quest_id), Progress(after))
        self.assertEqual(STORY.report(at("q_raid", "gather"), "q_raid", "gather").progress("q_raid"), Progress("faces"), "on parle sans attendre les autres")

    def test_des_quetes_jumelles_ne_paient_qu_une_fois(self):
        """Changer de camp ouvre la quête de l'autre camp. Elle se joue, elle se retient, et elle ne rapporte plus rien."""
        quests, scripts = copy.deepcopy((DATA["quests"], DATA["scripts"]))
        for name in ("q_oath_join", "q_free_join"):
            scripts[name]["world"] = {"chain_evidence": 1}
        story = Story(quests, scripts)

        def whole(state, quest_id):
            state = story.start(state, quest_id)
            while quest_id not in state.done:
                here, options = story.step(state, quest_id), story.options(state, quest_id)
                state = story.report(state, quest_id, here["id"], options[0]["id"] if options else None, count=state.progress(quest_id).count)
            return state

        first = whole(State(voie="Yin", level=60, lean="oathkeepers", done=frozenset({"q_still_night"})), "q_oath_join")
        self.assertEqual((first.gold, first.contributions), (26, (("chain_evidence", 1),)))
        self.assertTrue(first.items)
        other = replace(first, lean="unbound")
        self.assertEqual((story.paid(other, "q_oath_join"), story.paid(other, "q_free_join"), story.paid(other, "q_kwang_vow")), (True, False, True))
        second = whole(other, "q_free_join")
        self.assertLess(first.flags | first.done, second.flags | second.done)
        self.assertEqual((second.gold, second.items, second.contributions), (first.gold, first.items, first.contributions))

    def test_une_etape_refermee_laisse_sa_place(self):
        """Le camp a changé ailleurs : l'étape de l'ancien camp se refuse, et la quête reprend à celle du nouveau."""
        state = at("q_under_orea", "oath_door", lean="unbound")
        self.refused("Étape refermée : le monde a changé", state, "q_under_orea", "oath_door")
        self.assertEqual(STORY.refresh(state).progress("q_under_orea"), Progress("crew_tunnel"))
        still = at("q_under_orea", "ash_guards", 2, lean="unbound")
        self.assertEqual(STORY.refresh(still), still, "une étape ouverte garde son compteur")

    def test_chaque_refus_de_commencer(self):
        ready = State(voie="Yin", level=60, done=frozenset({"q_quay_murmurs", "q_bell"}))
        self.assertIsNone(STORY.refusal(ready, "q_tide_child"))
        for reason, state, quest_id, world in (
            ("Quête inconnue", ready, "q_nulle_part", LATE),
            ("Quête déjà terminée", replace(ready, done=ready.done | {"q_tide_child"}), "q_tide_child", LATE),
            ("Quête déjà commencée", STORY.start(ready, "q_tide_child"), "q_tide_child", LATE),
            ("Étape précédente manquante", replace(ready, done=frozenset({"q_bell"})), "q_tide_child", LATE),
            ("Niveau insuffisant", replace(ready, level=1), "q_tide_child", LATE),
            ("Quête pas encore ouverte", ready, "q_tide_child", World(week=2)),
            ("Le serveur n'a pas encore tranché", replace(ready, done=frozenset({"q_oaths"})), "q_first_step", LATE),
            ("Cette quête suit un autre choix", replace(ready, done=frozenset({"q_still_night"})), "q_oath_join", LATE),
        ):
            with self.subTest(reason):
                self.assertEqual(STORY.refusal(state, quest_id, world), reason)
                with self.assertRaisesRegex(StoryError, reason):
                    STORY.start(state, quest_id, world)

    def test_chaque_refus_d_avancer(self):
        rope = at("q_kwang_vow", DATA["scripts"]["q_kwang_vow"]["steps"][0]["id"])
        first = rope.progress("q_kwang_vow").step
        self.refused("Quête non commencée", State(voie="Kwang"), "q_bell", "clue")
        self.refused("Quête en pause : elle appartient à une autre voie", replace(rope, voie="Yin"), "q_kwang_vow", first)
        self.assertNotEqual(STORY.report(rope, "q_kwang_vow", first).progress("q_kwang_vow"), rope.progress("q_kwang_vow"))
        self.refused("Étape déjà franchie ou pas encore atteinte", rope, "q_kwang_vow", "ailleurs")
        choice = at("q_tide_child", "entrust")
        for option in (None, "nulle_part", "", 3):
            with self.subTest(option=option):
                self.refused("Choix indisponible", choice, "q_tide_child", "entrust", option)
        self.refused("Cette étape n'attend aucun choix", rope, "q_kwang_vow", first, "entrust_idran")


class ErreursDeChoix(Erreurs):
    def test_un_choix_ne_peut_pas_se_refaire(self):
        """Une étape réservée se rejoue quand on change de camp : un choix posé là se referait, et ses effets avec."""
        self.broken(lambda d: step(d, "q_under_orea", 6).update(when={"lean": ["none"]}), "q_under_orea.estran : un choix réservé pourrait se refaire")

    def test_une_replique_impossible_se_voit(self):
        """Une marque posée dans une quête que la ville n'a jamais ouverte ne peut pas coexister avec l'issue d'en face."""
        def line(d, **when):
            step(d, "q_second_veil", 0)["dialogue"].append({"id": "l99", "speaker": "narrator", "text": "Une phrase que personne n’entendra, puisque la ville a choisi autre chose.", "when": when})
        self.broken(lambda d: line(d, flag=["ramp_build"], outcome=["cindre_freed"]), r"q_second_veil\.\w+\.l99 : réplique inatteignable")
        self.broken(lambda d: line(d, flag=["ramp_build"], not_outcome=["cindre_fallen"]), r"q_second_veil\.\w+\.l99 : réplique inatteignable")


class ErreursDeJournal(Erreurs):
    def test_chaque_reecriture_peut_s_afficher(self):
        def first(d):
            d["scripts"]["q_second_veil"]["summary_after"].insert(0, {"text": "Une année a passé.", "when": None})

        def hidden(d):
            d["scripts"]["q_second_veil"]["summary_after"].append({"text": "Une année a passé.", "when": None})
        self.each([(first, "q_second_veil : journal, une réécriture sans condition doit rester la dernière"),
                   (hidden, "q_second_veil : journal, réécriture que personne ne lira")])


class Graine(unittest.TestCase):
    def test_une_graine_courte_est_refusee(self):
        def board(seed): return Board(DATA["missions"], DATA["meetings"], DATA["mission_rules"], DATA["choices"], seed)
        for seed in ("", "essai", "x" * (SEED_BYTES - 1), 7, None, b"x" * 32):
            with self.subTest(seed=seed), self.assertRaisesRegex(StoryError, "Graine du tableau trop courte"):
                board(seed)
        self.assertEqual([board(s).seed for s in (EXAMPLE, "x" * SEED_BYTES)], [EXAMPLE, "x" * SEED_BYTES])


# Écrites à la main, sans rien lire des données. Ce que dit le bulletin, la marque qu'il laisse, le sort de la ville.
BULLETINS = {
    ("q_storm", "storm_of_oaths"): {
        "vote_hold": ("La corde de l’Ancre : qu’elle tienne", "voted_hold", "Les Vannes tiennent"),
        "vote_ask": ("La corde du {titan} : qu’on lui parle", "voted_ask", "Le quartier marche"),
        "vote_open": ("La corde du fond : qu’on ouvre", "voted_open", "Le port des profondeurs"),
        "vote_abstain": ("Aucune. Tenir l’échelle des autres.", "voted_none", None)},
    ("q_lantern_night", "lantern_reading"): {
        "vote_read": ("La lire à voix haute, devant tout le monde", "voted_read", "Tout le monde sait"),
        "vote_seal": ("La garder sous clé, le temps de préparer la relève", "voted_seal", "Le tiroir fermé"),
        "vote_send": ("L’envoyer d’abord à Halmyre", "voted_send", "La réponse envoyée"),
        "vote_silent": ("Poser ta lanterne au milieu, sans choisir", "voted_silent", None)},
    ("q_cindre_vote", "cindre_wound"): {
        "vote_pull": ("Le câble noir : arracher l’Ancre", "voted_pull", "Le {titan} debout"),
        "vote_swear": ("Le câble de cuivre : la refaire, avec des volontaires", "voted_swear", "Mille mains"),
        "vote_tide": ("Le câble bleu : laver la plaie avec la marée", "voted_tide", "La marée chaude"),
        "vote_rest": ("Aucun. Rester près de sa tête, et lui tenir compagnie", "voted_rest", None)},
    ("q_memory_vote", "year_memory"): {
        "vote_keep": ("La porte des gardiens : une seule maison", "voted_keep", "La maison des noms"),
        "vote_return": ("La porte du fond : la rendre à Halmyre", "voted_return", "La dette rendue"),
        "vote_share": ("La porte de la rue : des cahiers partout", "voted_share", "Mille cahiers"),
        "vote_blank": ("Aucune. Rester pour ranger avec Relisène", "voted_blank", None)},
}
# Personne n'est venu, la ville n'était pas prête, ou personne ne l'a emporté.
SANS_MAJORITE = {
    "storm_of_oaths": ("Les Vannes tiennent", "Les rues noyées", "Le quartier marche"),
    "lantern_reading": ("Le tiroir fermé", "La phrase volée", "La phrase volée"),
    "cindre_wound": ("Mille mains", "La cité couchée", "Mille mains"),
    "year_memory": ("Mille cahiers", "Mille cahiers", "Mille cahiers"),
}


class Bulletins(unittest.TestCase):
    """La ville fait ce qu'elle a choisi, et chacun garde la marque du bulletin qu'il a lu."""
    def name(self, choice, ballots, expected=4):
        outcome = resolve_choice(choice, ballots, expected)["outcome"]
        return next(o["name"] for o in choice["outcomes"] if o["id"] == outcome)

    def test_chaque_bulletin_mene_au_sort_annonce(self):
        self.assertEqual({(c["ballot"]["quest_id"], c["id"]) for c in DATA["choices"].values()}, set(BULLETINS))
        for (quest_id, choice_id), rows in BULLETINS.items():
            choice, script = DATA["choices"][choice_id], DATA["scripts"][quest_id]
            ballot = choice["ballot"]
            labels = {o["id"]: o["label"] for s in script["steps"] if s["id"] == ballot["step_id"] for o in s["options"]}
            self.assertEqual(labels, {option: row[0] for option, row in rows.items()})
            marks = {row[1] for row in rows.values()}
            for option, (_, mark, name) in rows.items():
                with self.subTest(vote=option):
                    after = STORY.report(at(quest_id, ballot["step_id"]), quest_id, ballot["step_id"], option, World(week=script["opens_week"]))
                    self.assertEqual(after.flags & marks, {mark})
                    cast = ballot["options"][option]
                    if name is None:
                        self.assertIsNone(cast)
                    else:
                        self.assertEqual(self.name(choice, [("a", cast, 3), ("b", None, 3)]), name)

    def test_sans_majorite_chaque_vote_a_son_sort(self):
        self.assertEqual(set(SANS_MAJORITE), set(DATA["choices"]))
        for choice_id, (empty, unready, tie) in SANS_MAJORITE.items():
            with self.subTest(vote=choice_id):
                choice = DATA["choices"][choice_id]
                one, other = (o["id"] for o in choice["options"][:2])
                self.assertEqual(self.name(choice, []), empty)
                self.assertEqual(self.name(choice, [("a", one, 1)]), unready)
                self.assertEqual(self.name(choice, [("a", one, 3), ("b", other, 3)]), tie)
                self.assertEqual(self.name(choice, [("a", None, 3)]), tie)


# Quête, bulletin, étape qui le remplace, ce que la quête ajoute aux compteurs de la ville quand le vote est encore ouvert.
RECITS = {"storm_of_oaths": ("q_storm", "vote", "rung", (("families_sheltered", 1),)),
          "lantern_reading": ("q_lantern_night", "vote", "counted", ()),
          "cindre_wound": ("q_cindre_vote", "vote", "pulled", ()),
          "year_memory": ("q_memory_vote", "vote", "chosen", ())}


class Cloture(unittest.TestCase):
    """Un vote clos ne se rouvre pas. La quête qui portait le bulletin raconte la décision, et ne pèse plus sur rien."""

    def setUp(self):
        self.assertEqual(set(RECITS), set(DATA["choices"]))

    def worlds(self, choice_id):
        """Le monde pendant le vote, puis une fois clos, une fois par issue."""
        before, closing = {}, closing_weeks(DATA["choices"], DATA["events"])
        for other, row in DATA["choices"].items():
            if closing[other] < closing[choice_id]:
                before[other] = row["outcomes"][0]["id"]
        yield None, World(week=closing[choice_id], outcomes=tuple(before.items()))
        for outcome in DATA["choices"][choice_id]["outcomes"]:
            yield outcome["id"], World(week=52, outcomes=(*before.items(), (choice_id, outcome["id"])))

    def through(self, quest_id, world, stop=None, state=None):
        """Joue la quête, en s'arrêtant devant l'étape `stop`. Rend l'état et ce qui s'est dit à chaque étape."""
        heard = {}
        state = state or STORY.start(State(voie="Yin", level=60, done=frozenset(DATA["quests"][quest_id]["requires"])), quest_id, world)
        while quest_id not in state.done and (here := STORY.step(state, quest_id))["id"] != stop:
            heard[here["id"]] = [x["text"] for x in STORY.lines(state, quest_id, world)]
            options = STORY.options(state, quest_id, world)
            state = STORY.report(state, quest_id, here["id"], options[0]["id"] if options else None, world, state.progress(quest_id).count, 4)
        return state, heard

    def note(self, quest_id, key, value):
        return next(n["text"] for n in DATA["scripts"][quest_id]["summary_after"] if n["when"] == {key: [value]})

    def test_pendant_le_vote_puis_apres(self):
        for choice_id, (quest_id, ballot, told, given) in RECITS.items():
            marks = {row[1] for (_, c), rows in BULLETINS.items() if c == choice_id for row in rows.values()}
            earned = None
            for outcome, world in self.worlds(choice_id):
                with self.subTest(quest_id, issue=outcome):
                    state, heard = self.through(quest_id, world)
                    self.assertEqual((ballot in heard, told in heard), (outcome is None, outcome is not None))
                    self.assertEqual(len(state.flags & marks), outcome is None, "après la clôture, aucune marque de vote")
                    self.assertEqual(state.contributions, given if outcome is None else (), "après la clôture, la ville ne change plus")
                    self.assertEqual(STORY.journal(state, quest_id, world), self.note(quest_id, *(("outcome", outcome) if outcome else ("undecided", choice_id))))
                    earned = earned or (state.gold, state.items)
                    self.assertEqual((state.gold, state.items), earned, "arriver tard ne coûte rien")

    def test_chaque_issue_se_raconte_autrement(self):
        for choice_id, (quest_id, _, told, _) in RECITS.items():
            scenes = [tuple(self.through(quest_id, world)[1][told]) for outcome, world in self.worlds(choice_id) if outcome]
            self.assertEqual(len(set(scenes)), len(DATA["choices"][choice_id]["outcomes"]), quest_id)

    def test_le_vote_se_clot_pendant_qu_on_joue(self):
        for choice_id, (quest_id, ballot, told, _) in RECITS.items():
            (_, during), *closed = self.worlds(choice_id)
            waiting, _ = self.through(quest_id, during, stop=ballot)
            voted = STORY.report(waiting, quest_id, ballot, DATA["scripts"][quest_id]["steps"][[s["id"] for s in DATA["scripts"][quest_id]["steps"]].index(ballot)]["options"][0]["id"], during)
            for outcome, world in closed:
                with self.subTest(quest_id, issue=outcome):
                    with self.assertRaisesRegex(StoryError, "Étape refermée : le monde a changé"):
                        STORY.report(waiting, quest_id, ballot, next(iter(DATA["choices"][choice_id]["ballot"]["options"])), world)
                    self.assertEqual(STORY.refresh(waiting, world).progress(quest_id), Progress(told))
                    after = STORY.refresh(voted, world)
                    self.assertEqual(after, voted, "qui a voté garde son bulletin et ne réentend pas la soirée")
                    self.assertNotIn(told, self.through(quest_id, world, state=after)[1])


class ErreursDeBulletin(Erreurs):
    def test_un_vote_clos_se_raconte(self):
        for choice_id, (quest_id, ballot, told, _) in RECITS.items():
            at_ballot = [s["id"] for s in DATA["scripts"][quest_id]["steps"]].index(ballot)
            self.assertEqual(DATA["scripts"][quest_id]["steps"][at_ballot + 1]["id"], told)
            with self.subTest(quest_id):
                self.each([
                    (lambda d: step(d, quest_id, at_ballot).update(when=None), f"{choice_id}, {quest_id} : le bulletin ne se ferme pas avec le vote"),
                    (lambda d: step(d, quest_id, at_ballot)["options"].reverse(), "choix différents entre quests.json et le script"),
                    (lambda d: d["scripts"][quest_id]["steps"].pop(at_ballot + 1), "une seule étape raconte la décision"),
                    (lambda d: step(d, quest_id, at_ballot + 1).update(when=None), "une seule étape raconte la décision"),
                    (lambda d: step(d, quest_id, at_ballot + 1)["when"]["outcome"].pop(), "une seule étape raconte la décision"),
                    (lambda d: step(d, quest_id, at_ballot + 1)["dialogue"].pop(2), "une issue n'est racontée à personne"),
                    (lambda d: d["scripts"][quest_id]["summary_after"].pop(), "le journal ne dit pas ce que la ville a décidé"),
                    (lambda d: d["scripts"][quest_id]["summary_after"].pop(0), "le journal ne dit pas ce que la ville a décidé"),
                ])


class DerniereFete(unittest.TestCase):
    """La fin de l'année accueille aussi qui n'a joué que l'histoire principale, et n'a voté nulle part."""

    def test_personne_n_arrive_dans_une_fete_vide(self):
        for outcome in DATA["choices"]["cindre_wound"]["outcomes"]:
            world = World(week=52, outcomes=tuple((c["id"], outcome["id"] if c["id"] == "cindre_wound" else c["outcomes"][0]["id"]) for c in DATA["choices"].values()))
            for voie in ("Kwang", "Yin", "Voyageur"):
                with self.subTest(outcome["id"], voie=voie):
                    friends = STORY.lines(at("q_second_veil", "friends", voie=voie), "q_second_veil", world)
                    self.assertGreaterEqual(len(friends), 5, "l'étape compte cinq saluts")
                    self.assertIn("L’Ancre avait mangé ce souvenir en premier.", " ".join(x["text"] for x in friends), "qui a manqué le sac derrière la porte apprend quand même la vérité")

    def test_la_quatorzieme_lanterne_porte_ton_nom(self):
        everything = frozenset(f for s in DATA["scripts"].values() for f in (*s["sets"], *(f for x in s["steps"] for o in x["options"] for f in o["sets"])))
        for flags in (frozenset(), everything, everything - {"sail_own"}):
            lines = STORY.lines(at("q_second_veil", "thirteen", flags=flags), "q_second_veil", World(week=52))
            letters = [x for x in lines if "Toutes les lettres y sont." in x["text"]]  # la voile de l'an dernier en avait oublié une
            self.assertEqual(len(letters), "sail_own" in flags)
            yours = lines[:-1] if letters else lines
            self.assertEqual(lines[len(yours):], letters, "rien d'autre ne passe après ta lanterne")
            self.assertIn("C’est la tienne.", yours[-1]["text"])
            self.assertNotIn(yours[-1]["text"], [x["text"] for x in yours[:-1]])

    def test_la_boite_de_cindre_suit_la_ville(self):
        someone = at("q_second_veil", "friends", flags=frozenset({"home_cindre"}))
        for outcome in DATA["choices"]["cindre_wound"]["outcomes"]:
            heard = [x["id"] for x in STORY.lines(someone, "q_second_veil", World(week=52, outcomes=(("cindre_wound", outcome["id"]),)))]
            self.assertEqual(("l15" in heard, "l51" in heard), (outcome["id"] != "cindre_fallen", outcome["id"] == "cindre_fallen"))


class ErreursDePromesse(Erreurs):
    def test_une_monture_promise_est_remise(self):
        lost = "Monture promise que personne ne remet, ou remise sans quête"
        self.each([
            (lambda d: d["mounts"][-1].update(quest_id="q_bell"), lost),
            (lambda d: d["quests"]["q_first_friend"].update(special_reward=None), lost),
            (lambda d: d["mounts"].append({"id": "mount_de_trop", "quest_id": "q_bell", "name": "Mont", "family": "silt_otter"}), lost + " : .*mount_de_trop"),
        ])

    def test_une_annonce_dit_vrai(self):
        def issue(d, field, text):
            d["choices"]["year_memory"]["outcomes"][0][field] = text
        self.each([
            (lambda d: d["events"]["e_08"]["quest_ids"].append("q_stars"), r"e_08 : cite des quêtes que personne ne peut encore jouer, \['q_stars'\]"),
            (lambda d: d["events"]["e_08"]["quest_ids"].append("q_inventee"), "e_08 : cite des quêtes que personne ne peut encore jouer"),
            (lambda d: d["events"]["e_08"].update(effect="Collecte, soin fictif, protection."), "e_08.effect : une note de travail, « fictif »"),
            (lambda d: d["events"]["e_08"].update(name="Camp d'été"), "e_08.name : caractère interdit"),
            (lambda d: issue(d, "repair", "Des enquêtes de joueurs rapprochent les cahiers."), "year_memory.memory_kept.repair : une note de travail, « joueurs »"),
            (lambda d: issue(d, "gain", "Tu es enfin arrivé."), "year_memory.memory_kept.gain : accord qui suppose le genre"),
            (lambda d: d["choices"]["year_memory"]["options"][0].update(label="x" * 181), "181 caractères"),
        ])

    def test_le_monde_ne_sait_pas_qu_il_tourne_sur_une_machine(self):
        ours = "« serveur » : dans le monde, ce sont les villes"
        self.each([
            (lambda d: d["scripts"]["q_bell"].update(summary="Le serveur a voté, et la cloche se tait."), "q_bell.summary : " + ours),
            (lambda d: d["events"]["e_08"].update(effect="Choix du serveur sur les digues."), "e_08.effect : " + ours),
            (lambda d: d["chapters"]["ch3_storm_of_oaths"].update(summary="Le serveur décide du sort des Vannes-Basses."), "ch3_storm_of_oaths.summary : " + ours),
            (lambda d: d["choices"]["year_memory"]["outcomes"][0].update(gain="Une fête pour tous les Serveurs."), "year_memory.memory_kept.gain : " + ours),
            (lambda d: d["ruins"]["ruin_ash_04"].update(heart="Le mur porte le nom du serveur."), "ruin_ash_04.heart : " + ours),
        ])

    def test_un_chapitre_s_annonce_comme_le_reste(self):
        def chapter(**change):
            return lambda d: d["chapters"]["ch3_storm_of_oaths"].update(change)
        self.each([
            (chapter(title="x" * 49), "ch3_storm_of_oaths.title : 49 caractères"),
            (chapter(summary="x" * 261), "ch3_storm_of_oaths.summary : 261 caractères"),
            (chapter(question="Le repli narratif est-il prêt ?"), "ch3_storm_of_oaths.question : une note de travail, « repli »"),
            (chapter(question="Qu’as-tu promis, toi qui es venu ? Te voilà prêt."), "ch3_storm_of_oaths.question : accord qui suppose le genre"),
        ])

    def test_une_table_absente_ne_fait_pas_taire_son_controle(self):
        """La Ronde de la carte est écrite par un autre travail : si elle disparaît, on le sait, au lieu de ne plus rien comparer."""
        with mock.patch.object(checks, "ROUND", checks.ROUND.with_name("absente.json")), self.assertRaises(FileNotFoundError):
            checks.load()


class VilleVide(unittest.TestCase):
    """Un vote peut vider Cindre : ni vitres à laver, ni noce, ni file d'attente dans une ville où il n'y a plus personne."""
    closing = closing_weeks(DATA["choices"], DATA["events"])
    forges, own = ("cindre", "cindre_forges"), {"cindre_freed": "m_light_step", "cindre_sworn": "m_told_back", "cindre_tided": "m_bath_rules", "cindre_fallen": "m_left_behind"}

    def year(self, outcome, seed):
        results = {**histories(DATA["choices"])[seed % 4], "cindre_wound": outcome}
        return Board(DATA["missions"], DATA["meetings"], DATA["mission_rules"], DATA["choices"], f"graine d'essai {seed}").year(results, self.closing)

    def test_le_tableau_sait_que_la_ville_est_vide(self):
        for outcome, own in self.own.items():
            for seed in range(4):
                boards = self.year(outcome, seed)
                after = [(m, r) for week, board in boards.items() if week > self.closing["cindre_wound"] for m, r in board.items()]
                there = {(m, tuple(DATA["meetings"][r]["places"])) for m, r in after if DATA["missions"][m]["zone_id"] in self.forges}
                with self.subTest(outcome=outcome, seed=seed):
                    self.assertEqual({m for m, _ in after} & set(self.own.values()), {own})
                    self.assertEqual(any(DESERTED in DATA["meetings"][r]["places"] for _, r in after), outcome == "cindre_fallen")
                    if outcome == "cindre_fallen":
                        self.assertEqual(there, {("m_left_behind", (DESERTED,))})
                    before = {m for week, board in boards.items() if week <= self.closing["cindre_wound"] for m in board}
                    self.assertTrue(before & {"m_soup_ladle", "m_soot_windows"})

    def test_une_annee_de_plus_ou_de_moins_ne_change_rien_avant_le_vote(self):
        years = [self.year(outcome, 1) for outcome in self.own]
        for week in range(2, self.closing["cindre_wound"] + 1):
            self.assertEqual(len({tuple(y[week].items()) for y in years}), 1)

    def test_la_dame_aux_deux_fils_a_linge_suit_le_vote(self):
        lines = next(a for a in DATA["meetings"]["r_moving_window"]["answers"] if a["id"] == "help_hang")["reply"]
        for week, heard in ((34, "l01"), (35, "l02")):
            for results in histories(DATA["choices"]):
                world = world_at(results, self.closing, week)
                self.assertEqual([x["id"] for x in lines if matches(x["when"], State(voie="Yin"), world)], [heard])


class ErreursDeVilleVide(Erreurs):
    def test_rien_ne_se_joue_dans_une_ville_vide_sans_le_savoir(self):
        def gate(d): return d["dungeons"]["dg_mute_furnace"]["rooms"][0]["dialogue"]
        self.each([
            (lambda d: d["missions"]["m_soot_windows"].update(when=None), r"cindre_fallen : se jouent dans une ville vide sans le savoir, \['m_soot_windows'\]"),
            (lambda d: d["missions"]["m_told_back"]["when"].update(outcome=["cindre_sworn", "cindre_fallen"]), "sans le savoir, .*m_told_back"),
            (lambda d: d["missions"]["m_soup_ladle"].update(weeks=[5, 35]), "sans le savoir, .*m_soup_ladle"),
            (lambda d: step(d, "q_star_skin", 0).update(zone_id="cindre"), r"sans le savoir, .*q_star_skin\.\w+"),
            (lambda d: d["events"]["e_08"].update(start_day=240, end_day=246), "sans le savoir, .*e_08"),
            (lambda d: gate(d).pop(), "sans le savoir, .*dg_mute_furnace"),
            (lambda d: next(o for o in d["choices"]["cindre_wound"]["outcomes"] if "empties" in o)["empties"].append("cindre_moon"), "cindre_fallen : vide une zone inconnue"),
        ])


class Livrets(unittest.TestCase):
    def test_le_calendrier_dit_qui_decide(self):
        book = calendar(Reader(DATA))
        for (week, key), quests in branches(DATA["scripts"]).items():
            row = next(x for x in book.splitlines() if x.startswith(f"| {week} |"))
            self.assertIn(f'{SHARED[key]} : {" / ".join(DATA["quests"][q]["title"] for q in quests)}', row)

    def test_un_donjon_dit_s_il_a_un_mode_recit(self):
        told = [x for x in dungeon_booklet(Reader(DATA)).splitlines() if x.startswith("- **Mode récit**")]
        self.assertEqual(len(told), len(DATA["dungeons"]))
        self.assertEqual(sum(x.endswith("aucun") for x in told), sum(DATA["fights"][d]["story_mode"] is None for d in DATA["dungeons"]))


if __name__ == "__main__":
    unittest.main()
