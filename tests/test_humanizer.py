"""Tests for the humanizer module."""

from mania_bot.humanizer import (
    PRESETS,
    Humanizer,
    HumanizerConfig,
)


class TestHumanizerConfig:
    def test_defaults(self) -> None:
        config = HumanizerConfig()
        assert config.enabled is True
        assert config.timing_variance_ms == 5.0

    def test_presets_exist(self) -> None:
        assert "perfect" in PRESETS
        assert "subtle" in PRESETS
        assert "natural" in PRESETS
        assert "sloppy" in PRESETS

    def test_perfect_disabled(self) -> None:
        assert PRESETS["perfect"].enabled is False


class TestHumanizer:
    def test_perfect_no_offset(self) -> None:
        h = Humanizer(PRESETS["perfect"])
        for _ in range(100):
            assert h.offset_tap_time(1000) == 1000
            assert h.offset_hold_start(1000) == 1000
            assert h.offset_hold_end(1000) == 1000

    def test_tap_duration_perfect(self) -> None:
        h = Humanizer(PRESETS["perfect"])
        assert h.get_tap_duration() == 20.0

    def test_humanized_has_variance(self) -> None:
        h = Humanizer(
            HumanizerConfig(
                enabled=True,
                timing_variance_ms=10.0,
                seed=42,
            )
        )
        offsets = set()
        for _ in range(50):
            offsets.add(h.offset_tap_time(1000))
        assert len(offsets) > 1

    def test_seed_reproducibility(self) -> None:
        config = HumanizerConfig(enabled=True, timing_variance_ms=10.0, seed=123)
        h1 = Humanizer(config)
        h2 = Humanizer(config)
        results1 = [h1.offset_tap_time(1000) for _ in range(20)]
        results2 = [h2.offset_tap_time(1000) for _ in range(20)]
        assert results1 == results2

    def test_density_calculation(self) -> None:
        h = Humanizer()
        all_times = [100, 120, 140, 160, 500, 1000]
        dense = h.calculate_density(130, all_times, window_ms=50)
        sparse = h.calculate_density(1000, all_times, window_ms=50)
        assert dense > sparse

    def test_tap_duration_range(self) -> None:
        config = HumanizerConfig(
            enabled=True,
            tap_duration_min_ms=15.0,
            tap_duration_max_ms=35.0,
            seed=42,
        )
        h = Humanizer(config)
        for _ in range(100):
            dur = h.get_tap_duration()
            assert 15.0 <= dur <= 35.0
