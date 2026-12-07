"""Fixed-timestep accumulator for deterministic real-time simulation.

Rendering runs as fast as the display allows, but the simulation always
advances in identical ``step`` increments. This keeps physics and combat
timing stable regardless of frame rate.
"""


class FixedTimestep:
    """Converts variable frame times into a whole number of fixed simulation steps."""

    def __init__(self, step: float, max_frame_time: float = 0.25) -> None:
        """Create the accumulator.

        Args:
            step: Simulation step length in seconds (e.g. ``1 / 60``).
            max_frame_time: Upper bound on a single frame's time, which stops a
                long stall (window drag, breakpoint) from triggering a burst of
                catch-up steps (the "spiral of death").
        """
        if step <= 0:
            raise ValueError("step must be positive")
        self.step = step
        self.max_frame_time = max_frame_time
        self._accumulator = 0.0

    def advance(self, frame_time: float) -> int:
        """Add ``frame_time`` seconds and return how many simulation steps to run."""
        self._accumulator += min(max(frame_time, 0.0), self.max_frame_time)
        steps = int(self._accumulator // self.step)
        self._accumulator -= steps * self.step
        return steps

    @property
    def alpha(self) -> float:
        """Fraction of a step left in the accumulator, for render interpolation."""
        return self._accumulator / self.step
