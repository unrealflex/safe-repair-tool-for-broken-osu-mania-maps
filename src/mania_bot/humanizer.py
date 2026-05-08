"""Humanization engine to make autoplayer inputs look more natural."""

from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass
class HumanizerConfig:
    """Configuration for humanization behavior.

    Attributes:
        enabled: Whether humanization is active.
        timing_variance_ms: Max random offset added to note timing (ms).
        hold_start_variance_ms: Max random offset for hold note press timing.
        hold_end_variance_ms: Max random offset for hold note release timing.
        tap_duration_min_ms: Minimum tap key hold duration.
        tap_duration_max_ms: Maximum tap key hold duration.
        early_bias: Bias toward hitting early (negative = early, positive = late).
            Range: -1.0 to 1.0
        density_scaling: Scale variance based on note density.
            Higher values = more variance in dense sections.
        seed: Random seed for reproducibility. None = random.
    """

    enabled: bool = True
    timing_variance_ms: float = 5.0
    hold_start_variance_ms: float = 3.0
    hold_end_variance_ms: float = 5.0
    tap_duration_min_ms: float = 15.0
    tap_duration_max_ms: float = 35.0
    early_bias: float = -0.5
    density_scaling: float = 0.5
    seed: int | None = None


PRESET_PERFECT = HumanizerConfig(
    enabled=False,
)

PRESET_SUBTLE = HumanizerConfig(
    enabled=True,
    timing_variance_ms=3.0,
    hold_start_variance_ms=2.0,
    hold_end_variance_ms=3.0,
    tap_duration_min_ms=18.0,
    tap_duration_max_ms=28.0,
    early_bias=-0.3,
    density_scaling=0.3,
)

PRESET_NATURAL = HumanizerConfig(
    enabled=True,
    timing_variance_ms=8.0,
    hold_start_variance_ms=5.0,
    hold_end_variance_ms=8.0,
    tap_duration_min_ms=15.0,
    tap_duration_max_ms=40.0,
    early_bias=-0.5,
    density_scaling=0.6,
)

PRESET_SLOPPY = HumanizerConfig(
    enabled=True,
    timing_variance_ms=15.0,
    hold_start_variance_ms=10.0,
    hold_end_variance_ms=15.0,
    tap_duration_min_ms=12.0,
    tap_duration_max_ms=50.0,
    early_bias=-0.2,
    density_scaling=0.8,
)

PRESETS: dict[str, HumanizerConfig] = {
    "perfect": PRESET_PERFECT,
    "subtle": PRESET_SUBTLE,
    "natural": PRESET_NATURAL,
    "sloppy": PRESET_SLOPPY,
}


class Humanizer:
    """Applies humanization offsets to note timings."""

    def __init__(self, config: HumanizerConfig | None = None) -> None:
        self._config = config or HumanizerConfig()
        self._rng = random.Random(self._config.seed)

    @property
    def config(self) -> HumanizerConfig:
        return self._config

    @config.setter
    def config(self, value: HumanizerConfig) -> None:
        self._config = value
        self._rng = random.Random(value.seed)

    def offset_tap_time(self, base_time: int, density: float = 1.0) -> int:
        if not self._config.enabled:
            return base_time

        variance = self._config.timing_variance_ms
        if self._config.density_scaling > 0:
            variance *= 1.0 + (density - 1.0) * self._config.density_scaling

        offset = self._rng.gauss(self._config.early_bias, variance / 2.0)
        offset = max(-variance, min(variance, offset))
        return base_time + int(offset)

    def offset_hold_start(self, base_time: int, density: float = 1.0) -> int:
        if not self._config.enabled:
            return base_time

        variance = self._config.hold_start_variance_ms
        offset = self._rng.gauss(self._config.early_bias * 0.5, variance / 2.0)
        offset = max(-variance, min(variance, offset))
        return base_time + int(offset)

    def offset_hold_end(self, base_time: int) -> int:
        if not self._config.enabled:
            return base_time

        variance = self._config.hold_end_variance_ms
        offset = self._rng.gauss(0, variance / 2.0)
        offset = max(-variance, min(variance, offset))
        return base_time + int(offset)

    def get_tap_duration(self) -> float:
        if not self._config.enabled:
            return 20.0
        return self._rng.uniform(
            self._config.tap_duration_min_ms,
            self._config.tap_duration_max_ms,
        )

    def calculate_density(
        self,
        note_time: int,
        all_times: list[int],
        window_ms: int = 200,
    ) -> float:
        """Calculate local note density around a given time.

        Returns a value >= 1.0, where 1.0 means isolated note
        and higher values mean denser sections.
        """
        count = 0
        for t in all_times:
            if abs(t - note_time) <= window_ms:
                count += 1
        return max(1.0, count / 3.0)
