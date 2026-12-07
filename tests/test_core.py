import pytest

from rpg.core.clock import FixedTimestep
from rpg.core.events import Event, EventBus
from rpg.core.geometry import Rect, Vec2


class TestVec2:
    def test_arithmetic(self) -> None:
        assert Vec2(1, 2) + Vec2(3, 4) == Vec2(4, 6)
        assert Vec2(3, 4) - Vec2(1, 1) == Vec2(2, 3)
        assert Vec2(1, -2) * 3 == Vec2(3, -6)

    def test_normalized_zero_vector_is_safe(self) -> None:
        assert Vec2().normalized() == Vec2()

    def test_normalized_has_unit_length(self) -> None:
        assert Vec2(3, 4).normalized().length() == pytest.approx(1.0)


class TestRect:
    def test_overlap(self) -> None:
        assert Rect(0, 0, 10, 10).intersects(Rect(5, 5, 10, 10))

    def test_touching_edges_do_not_overlap(self) -> None:
        assert not Rect(0, 0, 10, 10).intersects(Rect(10, 0, 10, 10))

    def test_centered(self) -> None:
        rect = Rect.centered(Vec2(10, 10), 4, 6)
        assert (rect.left, rect.top, rect.right, rect.bottom) == (8, 7, 12, 13)
        assert rect.center == Vec2(10, 10)


class TestEventBus:
    def test_publish_reaches_subscribers(self) -> None:
        bus = EventBus()
        received: list[Event] = []
        bus.subscribe("hit", received.append)
        bus.publish("hit", amount=5)
        assert received == [Event("hit", {"amount": 5})]

    def test_unsubscribe(self) -> None:
        bus = EventBus()
        received: list[Event] = []
        bus.subscribe("hit", received.append)
        bus.unsubscribe("hit", received.append)
        bus.publish("hit")
        assert received == []


class TestFixedTimestep:
    def test_accumulates_partial_frames(self) -> None:
        clock = FixedTimestep(step=0.1)
        assert clock.advance(0.05) == 0
        assert clock.advance(0.06) == 1
        assert clock.alpha == pytest.approx(0.1)

    def test_clamps_long_frames(self) -> None:
        clock = FixedTimestep(step=0.01, max_frame_time=0.05)
        assert clock.advance(10.0) == 5

    def test_rejects_non_positive_step(self) -> None:
        with pytest.raises(ValueError):
            FixedTimestep(step=0)
