"""Ce qui relie l'évolution au reste du jeu. Chaque partie a ses essais ; ici, on vérifie que `Game` les a bien branchées ensemble."""
from tests.estate.test_falls import A, B, DUEL, WILD, FallBase

OUTFIT = "outfit_thousand"


class WiringTest(FallBase):
    """Une vraie chute, un vrai baluchon, et le rangement que le serveur lance chaque heure."""

    def setUp(self):
        super().setUp()
        self.e, self.o = self.g.evolution, self.g.outfits
        self.w.apply(self.e.fact, A, "dungeon", "dg_thousand_names")
        self.do(A, "outfit.wear", OUTFIT, self.o.rows[OUTFIT]["looks"][0]["id"])

    def fallen(self, zone):
        """Tombe là-bas. La tenue doit y être restée, même avec un sac vide."""
        self.go(zone, A, B)
        self.assertEqual(self.f.risk(A, zone)["outfit"], OUTFIT)
        bid = self.die()["bundle"]
        self.assertEqual((self.o.worn(A), self.o.state(A, OUTFIT), self.f.bundles[bid]["outfit"]), (None, "fallen", OUTFIT))
        return bid

    def test_its_owner_brings_it_back_whole(self):
        self.untie(A, self.fallen(WILD))
        self.assertEqual((self.o.state(A, OUTFIT), self.e.done(A, "outfit_lost")), (None, frozenset()))

    def test_taken_by_someone_else_it_must_be_sewn_again(self):
        self.untie(B, self.fallen(DUEL))
        self.assertEqual((self.o.state(A, OUTFIT), (B, OUTFIT) in self.o.owned, self.e.done(A, "outfit_lost")), ("lost", False, {OUTFIT}))

    def test_left_too_long_it_is_lost(self):
        bid = self.fallen(WILD)
        self.w.now = self.f.bundles[bid]["until"]
        self.g.hourly()
        self.assertEqual((self.o.state(A, OUTFIT), self.f.bundles), ("lost", {}))

    def test_the_server_engraves_each_finished_tide(self):
        """Sans cela, chaque regard posé sur quelqu'un recompterait tous les donjons finis sans aide depuis l'ouverture."""
        for dungeon in self.e.r["rules"]["groups"]["eleven"][:3]:
            self.e.solo.setdefault((1, A), {})[dungeon] = .5
        self.g.hourly()
        self.assertEqual(self.e.crowns, {})
        self.w.now = 24.0 * self.e.r["knots"]["tide_days"]
        self.g.hourly()
        self.assertEqual((self.e.crowns, self.e.solo, self.e.holder()), ({1: A}, {}, A))
