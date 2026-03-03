"""Step-level timing utilities for performance tests.

Usage:
    from tests.performance.timer import StepTimer, PipelineTimer

    with StepTimer("ffmpeg_edit") as t:
        run_ffmpeg(...)
    assert t.elapsed < 15.0

    pt = PipelineTimer()
    with pt.step("search"):
        search(...)
    with pt.step("edit"):
        edit(...)
    pt.assert_total_under(31.0)
    pt.report()
"""

from __future__ import annotations

import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Generator


@dataclass
class StepTimer:
    """Context manager that measures elapsed time for a single step.

    Attributes:
        name: Human-readable label for this step.
        elapsed: Seconds elapsed (set after __exit__).
    """

    name: str
    elapsed: float = field(default=0.0, init=False)
    _start: float = field(default=0.0, init=False, repr=False)

    def __enter__(self) -> "StepTimer":
        self._start = time.perf_counter()
        return self

    def __exit__(self, *_) -> None:
        self.elapsed = time.perf_counter() - self._start

    def assert_under(self, limit_sec: float) -> None:
        """Assert that this step completed within *limit_sec* seconds."""
        assert self.elapsed < limit_sec, (
            f"[{self.name}] SLA breach: {self.elapsed:.2f}s >= {limit_sec}s"
        )


class PipelineTimer:
    """Collect timing data across multiple named pipeline steps.

    Example:
        pt = PipelineTimer()
        with pt.step("search"):
            ...
        with pt.step("edit"):
            ...
        pt.assert_step_under("search", 1.0)   # cache-hit SLA
        pt.assert_total_under(31.0)
        pt.report()
    """

    def __init__(self) -> None:
        self._steps: list[StepTimer] = []

    @contextmanager
    def step(self, name: str) -> Generator[StepTimer, None, None]:
        """Context manager that records a named step."""
        t = StepTimer(name=name)
        with t:
            yield t
        self._steps.append(t)

    @property
    def total_elapsed(self) -> float:
        """Sum of all recorded step durations."""
        return sum(s.elapsed for s in self._steps)

    def get_step(self, name: str) -> StepTimer | None:
        """Return the StepTimer for a given step name, or None."""
        for s in self._steps:
            if s.name == name:
                return s
        return None

    def assert_step_under(self, name: str, limit_sec: float) -> None:
        """Assert that a named step completed within *limit_sec* seconds."""
        s = self.get_step(name)
        assert s is not None, f"Step '{name}' was not recorded"
        s.assert_under(limit_sec)

    def assert_total_under(self, limit_sec: float) -> None:
        """Assert that the sum of all steps is under *limit_sec* seconds."""
        total = self.total_elapsed
        assert total < limit_sec, (
            f"Pipeline total SLA breach: {total:.2f}s >= {limit_sec}s\n"
            + self._breakdown()
        )

    def _breakdown(self) -> str:
        lines = ["Step breakdown:"]
        for s in self._steps:
            lines.append(f"  {s.name:<30} {s.elapsed:.3f}s")
        return "\n".join(lines)

    def report(self) -> str:
        """Return a formatted timing report string (also prints to stdout)."""
        header = f"{'Step':<30} {'Elapsed':>10}"
        sep = "-" * 42
        rows = [f"{s.name:<30} {s.elapsed:>9.3f}s" for s in self._steps]
        footer = f"{'TOTAL':<30} {self.total_elapsed:>9.3f}s"
        lines = [header, sep] + rows + [sep, footer]
        output = "\n".join(lines)
        print(output)
        return output
