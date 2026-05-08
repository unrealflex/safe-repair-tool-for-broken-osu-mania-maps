"""Tests for the key simulator module."""

from mania_bot.key_simulator import (
    DEFAULT_4K_KEYS,
    DEFAULT_7K_KEYS,
    KEY_PRESETS,
    KeySimulator,
)


class TestKeyPresets:
    def test_4k_preset(self) -> None:
        assert KEY_PRESETS[4] == DEFAULT_4K_KEYS
        assert len(DEFAULT_4K_KEYS) == 4

    def test_7k_preset(self) -> None:
        assert KEY_PRESETS[7] == DEFAULT_7K_KEYS
        assert len(DEFAULT_7K_KEYS) == 7

    def test_all_presets_correct_length(self) -> None:
        for count, keys in KEY_PRESETS.items():
            assert len(keys) == count


class TestKeySimulator:
    def test_default_4k(self) -> None:
        sim = KeySimulator(column_count=4)
        assert sim.column_count == 4

    def test_custom_keys(self) -> None:
        sim = KeySimulator(keys=["a", "s", "d", "f"])
        assert sim.keys == ["a", "s", "d", "f"]
        assert sim.column_count == 4

    def test_set_keys(self) -> None:
        sim = KeySimulator(column_count=4)
        sim.keys = ["q", "w", "e", "r"]
        assert sim.keys == ["q", "w", "e", "r"]

    def test_release_all_no_error(self) -> None:
        sim = KeySimulator(column_count=4)
        sim.release_all()

    def test_cleanup_no_error(self) -> None:
        sim = KeySimulator(column_count=4)
        sim.cleanup()
