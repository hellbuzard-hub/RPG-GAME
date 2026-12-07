import random

import pytest

from rpg.data.loader import GameData, load_game_data


@pytest.fixture(scope="session")
def game_data() -> GameData:
    return load_game_data()


@pytest.fixture
def rng() -> random.Random:
    return random.Random(1234)
