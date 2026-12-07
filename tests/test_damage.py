import random

import pytest

from rpg.systems.damage import DamageRules, base_damage, calculate_damage

NO_RANDOM = DamageRules(crit_multiplier=2.0, variance=0.0, minimum=1)


class TestBaseDamage:
    def test_no_defense_is_full_attack(self) -> None:
        assert base_damage(10, 0) == 10

    def test_defense_equal_to_attack_halves(self) -> None:
        assert base_damage(10, 10) == 5

    def test_zero_attack(self) -> None:
        assert base_damage(0, 5) == 0

    def test_defense_has_diminishing_returns(self) -> None:
        assert base_damage(10, 10) - base_damage(10, 20) < base_damage(10, 0) - base_damage(10, 10)

    def test_negative_input_rejected(self) -> None:
        with pytest.raises(ValueError):
            base_damage(-1, 0)


class TestCalculateDamage:
    def test_deterministic_without_variance_or_crit(self, rng: random.Random) -> None:
        result = calculate_damage(12, 6, crit_chance=0.0, rules=NO_RANDOM, rng=rng)
        assert result.amount == 8  # 144 / 18
        assert not result.critical

    def test_guaranteed_crit_applies_multiplier(self, rng: random.Random) -> None:
        result = calculate_damage(12, 6, crit_chance=1.0, rules=NO_RANDOM, rng=rng)
        assert result.amount == 16
        assert result.critical

    def test_crit_chance_above_one_is_clamped(self, rng: random.Random) -> None:
        assert calculate_damage(10, 0, 5.0, NO_RANDOM, rng).critical

    def test_minimum_damage_floor(self, rng: random.Random) -> None:
        assert calculate_damage(0, 50, 0.0, NO_RANDOM, rng).amount == 1

    def test_variance_stays_within_bounds(self) -> None:
        rules = DamageRules(crit_multiplier=1.0, variance=0.2, minimum=0)
        rng = random.Random(0)
        amounts = {calculate_damage(100, 0, 0.0, rules, rng).amount for _ in range(500)}
        assert min(amounts) >= 80
        assert max(amounts) <= 120
        assert len(amounts) > 10

    def test_same_seed_same_result(self) -> None:
        rules = DamageRules(crit_multiplier=2.0, variance=0.15)
        rolls_a = [calculate_damage(20, 5, 0.3, rules, random.Random(7)) for _ in range(3)]
        rolls_b = [calculate_damage(20, 5, 0.3, rules, random.Random(7)) for _ in range(3)]
        assert rolls_a == rolls_b

    @pytest.mark.parametrize(
        "kwargs", [{"crit_multiplier": 0.5}, {"variance": 1.0}, {"variance": -0.1}, {"minimum": -1}]
    )
    def test_invalid_rules(self, kwargs: dict[str, float]) -> None:
        with pytest.raises(ValueError):
            DamageRules(**kwargs)  # type: ignore[arg-type]
