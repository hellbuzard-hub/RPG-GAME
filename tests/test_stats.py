import pytest

from rpg.entities.stats import Progression, Stats, XpCurve


def test_stats_add() -> None:
    total = Stats(10, 2, 1, 100.0, 0.05) + Stats(5, 3, 0, 10.0, 0.05)
    assert (total.max_hp, total.attack, total.defense, total.speed) == (15, 5, 1, 110.0)
    assert total.crit_chance == pytest.approx(0.10)


def test_stats_scaled() -> None:
    assert Stats(2, 1, 1, 0.0, 0.0).scaled(3) == Stats(6, 3, 3, 0.0, 0.0)


class TestProgression:
    curve = XpCurve(base=100, exponent=1.0, max_level=5)

    def test_xp_required_follows_curve(self) -> None:
        assert self.curve.required(1) == 100
        assert self.curve.required(3) == 300

    def test_gain_without_level_up(self) -> None:
        prog = Progression(self.curve)
        assert prog.gain(50) == 0
        assert (prog.level, prog.xp, prog.xp_to_next_level()) == (1, 50, 50)

    def test_gain_multiple_levels_carries_remainder(self) -> None:
        prog = Progression(self.curve)
        assert prog.gain(100 + 200 + 25) == 2
        assert (prog.level, prog.xp) == (3, 25)

    def test_level_cap(self) -> None:
        prog = Progression(self.curve)
        prog.gain(10_000)
        assert prog.level == 5
        assert prog.xp == 0
        assert prog.xp_to_next_level() == 0
        assert prog.gain(500) == 0

    def test_negative_xp_rejected(self) -> None:
        with pytest.raises(ValueError):
            Progression(self.curve).gain(-1)

    def test_invalid_curve_rejected(self) -> None:
        with pytest.raises(ValueError):
            XpCurve(base=0, exponent=1.0, max_level=10)
