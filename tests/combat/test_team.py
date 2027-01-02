"""Coups d'équipe : partager, encaisser, soigner la plaie, briser le rempart. Seul, aucun n'existe."""
import unittest

from tools.combat.bots import build
from tools.combat.engine import Combat
from tools.combat.reference import Reference

REF = Reference.load()


def scene(boss, *classes, level=20, dist=6):
    f = Combat(REF, 3, arena=18)
    team = [f.add_player(REF.character(**build(REF, c, level, "epic")), -dist, i * 9 - 9 * (len(classes) - 1) / 2) for i, c in enumerate(classes)]
    b = f.add_creature(REF.creature(boss), 0, 0)
    for u in team:
        u.hp = u.hp_max = 1e6                       # on mesure les coups, personne ne tombe
        u.resist = {}
    return f, team, b


def order(f, b, ability, target=None):
    """Le boss lance ce coup maintenant, et plus rien d'autre ensuite."""
    b.cooldowns.clear()
    for a in b.stats["abilities"].values():
        if a["id"] != ability:
            b.cooldowns[a["id"]] = 1000
    b.busy_until = 0.0
    ok, why = f._begin(b, ability, target.uid, None)[:2]
    assert ok, why


def wait(f, seconds, each=lambda: None):
    seen = []
    for _ in range(int(seconds * 20)):
        each()
        seen += f.step()
    return seen


def hurt(seen, u, via):
    return sum(e["amount"] for e in seen if e["kind"] == "damage" and e["uid"] == u.uid and e.get("via") == via)


def used(f, seconds=90):
    seen = wait(f, seconds)
    return {e["ability"] for e in seen if e["kind"] == "ability"}


class TeamTest(unittest.TestCase):
    def test_none_of_it_exists_against_one_person(self):
        for boss, row in REF.creature_combat.items():
            team = {a["id"] for a in row["attacks"] if "team_min" in a}
            if not team:
                continue
            f, (u,), b = scene(boss, "blade", dist=2)
            alone = used(f)
            self.assertFalse(alone & team, boss)
            f, people, b = scene(boss, "blade", "staff", dist=2)
            self.assertTrue(used(f) & team, boss + " : à deux, ces coups doivent venir")

    def test_someone_down_still_counts_and_someone_gone_does_not(self):
        f, (a, c), b = scene("oath_clerk", "blade", "staff")
        self.assertEqual(f.party(b), 2)
        c.hp, c.alive = 0, False                       # tomber n'adoucit pas le combat : sinon il vaudrait mieux perdre quelqu'un
        self.assertEqual(f.party(b), 2)
        f.withdraw(c.uid)
        self.assertEqual(f.party(b), 1)

    def test_sharing_divides_the_blow(self):
        def blow(near):
            f, team, b = scene("oath_clerk", "blade", "staff", "bow")
            for i, u in enumerate(team):
                u.x, u.y = -6, i * (1 if i < near else 7)
            order(f, b, "ca_clerk_sign", team[0])
            seen = wait(f, 4.5)
            return [hurt(seen, u, "ca_clerk_sign") for u in team]
        alone, pair, all_ = blow(1), blow(2), blow(3)
        self.assertEqual((alone[1], alone[2], pair[2]), (0, 0, 0))
        self.assertAlmostEqual(alone[0] / all_[0], 3, delta=.4)
        self.assertAlmostEqual(pair[0] / all_[0], 1.5, delta=.25)
        self.assertGreater(min(all_), 0)

    def test_a_dodge_does_not_escape_a_shared_blow(self):
        f, team, b = scene("oath_clerk", "blade", "staff")
        order(f, b, "ca_clerk_sign", team[0])
        seen = wait(f, 4.5, lambda: f.dodge(team[0].uid, 0, 1))
        self.assertGreater(hurt(seen, team[0], "ca_clerk_sign"), 0)

    def test_the_brunt_is_for_who_can_carry_it(self):
        def blow(cls, guard=False):
            f, team, b = scene("oath_clerk", cls, "staff")
            order(f, b, "ca_clerk_seal", team[0])
            end = b.action["end"]
            seen = wait(f, 3.4, lambda: guard and end - .2 <= f.now and f.cast(team[0].uid, "ab_sword_3", None, (b.x, b.y)))
            armor = team[0].stats["armor"]
            return hurt(seen, team[0], "ca_clerk_seal") * (100 + armor) / 100
        tank, fragile = blow("axe"), blow("bow")
        self.assertAlmostEqual(tank / fragile, .5, delta=.08)
        self.assertEqual(blow("blade", guard=True), 0)       # une garde juste l'arrête tout entier

    def test_a_wound_closes_with_care_or_bursts(self):
        for care in (True, False):
            f, team, b = scene("rust_knot", "blade", "bow")
            team[1].x = -14
            far = team[1]
            far.hp = far.hp_max * .5
            order(f, b, "ca_knot_splinter", team[0])         # visée au contact, elle part quand même au plus loin
            seen = wait(f, 2)
            self.assertEqual([e["uid"] for e in seen if e["kind"] == "wound"], [far.uid])
            wait(f, 2)
            if care:
                far.hp = far.hp_max * .95
            seen = wait(f, 9)
            self.assertEqual([e["kind"] for e in seen if e["kind"] == "sewn"], ["sewn"] * care)
            self.assertEqual(hurt(seen, far, "wound") > 0, not care)
            self.assertEqual(far.wounds, [])

    def test_a_wound_whose_owner_has_left_harms_no_one(self):
        f, team, b = scene("rust_knot", "blade", "bow")
        for u in team:
            u.hp = u.hp_max * .5
        order(f, b, "ca_knot_splinter", team[0])
        wait(f, 2)
        far = next(u for u in team if u.wounds)
        f.withdraw(b.uid)
        wait(f, 10)
        self.assertEqual(far.wounds, [])

    def test_the_ward_breaks_or_everyone_pays(self):
        for push in (True, False):
            f, team, b = scene("oath_clerk", "blade", "staff", "bow")
            order(f, b, "ca_clerk_page", team[0])
            self.assertAlmostEqual(b.shield, b.hp_max * b.stats["abilities"]["ca_clerk_page"]["ward"])
            hp = b.hp
            if push:
                f._damage(team[2], b, b.hp_max * .5)
                self.assertIsNone(b.action)
                self.assertGreater(b.staggered_until, f.now)
                self.assertGreater(b.cooldowns["ca_clerk_page"], f.now + 30)
            seen = wait(f, 8)
            self.assertEqual(any(e["kind"] == "ward_broken" for e in seen), push)
            self.assertEqual([hurt(seen, u, "ca_clerk_page") > 0 for u in team], [not push] * 3)
            self.assertEqual(b.shield, 0)                    # rien ne reste du rempart, dans les deux cas

    def test_a_ward_falls_with_the_gesture_it_covered(self):
        f, team, b = scene("oath_clerk", "blade", "staff")
        order(f, b, "ca_clerk_page", team[0])
        f._poise(b, 1e9)
        self.assertEqual((b.action, b.shield), (None, 0))

    def test_a_ward_cannot_be_cut_only_broken(self):
        f, team, b = scene("oath_clerk", "blade", "staff", dist=2)
        order(f, b, "ca_clerk_page", team[0])
        for u in team:
            u.gauge = 5
            f.cast(u.uid, {"blade": "ab_sword_5", "staff": "ab_staff_5"}[u.stats["class_id"]], b.uid, (b.x, b.y))
        wait(f, 1.5)
        self.assertIsNotNone(b.action)


if __name__ == "__main__":
    unittest.main()
