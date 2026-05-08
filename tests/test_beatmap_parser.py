"""Tests for the beatmap parser."""

import tempfile
from pathlib import Path

import pytest

from mania_bot.beatmap_parser import (
    Note,
    parse_beatmap,
    parse_hit_object,
    parse_timing_point,
)

SAMPLE_BEATMAP = """\
osu file format v14

[General]
AudioFilename: audio.mp3
AudioLeadIn: 0
Mode: 3

[Metadata]
Title:Test Song
TitleUnicode:Test Song Unicode
Artist:Test Artist
ArtistUnicode:Test Artist Unicode
Creator:TestMapper
Version:Hard
BeatmapID:12345
BeatmapSetID:6789

[Difficulty]
HPDrainRate:7
CircleSize:4
OverallDifficulty:8
ApproachRate:9
SliderMultiplier:1.4
SliderTickRate:1

[TimingPoints]
0,333.33,4,1,0,100,1,0
10000,-50,4,2,0,80,0,0

[HitObjects]
64,192,1000,1,0,0:0:0:0:
192,192,1200,1,0,0:0:0:0:
320,192,1400,1,0,0:0:0:0:
448,192,1600,1,0,0:0:0:0:
64,192,2000,128,0,3000:0:0:0:0:
192,192,2500,1,0,0:0:0:0:
"""


@pytest.fixture
def sample_beatmap_path() -> Path:
    with tempfile.NamedTemporaryFile(mode="w", suffix=".osu", delete=False, encoding="utf-8") as f:
        f.write(SAMPLE_BEATMAP)
        return Path(f.name)


class TestTimingPointParser:
    def test_uninherited(self) -> None:
        tp = parse_timing_point("0,333.33,4,1,0,100,1,0")
        assert tp is not None
        assert tp.time == 0
        assert abs(tp.beat_length - 333.33) < 0.01
        assert tp.meter == 4
        assert tp.uninherited is True
        assert abs(tp.bpm - 180.0) < 0.1

    def test_inherited(self) -> None:
        tp = parse_timing_point("10000,-50,4,2,0,80,0,0")
        assert tp is not None
        assert tp.time == 10000
        assert tp.uninherited is False
        assert abs(tp.slider_velocity_multiplier - 2.0) < 0.01

    def test_invalid(self) -> None:
        assert parse_timing_point("") is None
        assert parse_timing_point("abc") is None


class TestHitObjectParser:
    def test_tap_note_column_0(self) -> None:
        note = parse_hit_object("64,192,1000,1,0,0:0:0:0:", 4)
        assert note is not None
        assert note.column == 0
        assert note.time == 1000
        assert note.is_hold is False

    def test_tap_note_column_1(self) -> None:
        note = parse_hit_object("192,192,1200,1,0,0:0:0:0:", 4)
        assert note is not None
        assert note.column == 1

    def test_tap_note_column_2(self) -> None:
        note = parse_hit_object("320,192,1400,1,0,0:0:0:0:", 4)
        assert note is not None
        assert note.column == 2

    def test_tap_note_column_3(self) -> None:
        note = parse_hit_object("448,192,1600,1,0,0:0:0:0:", 4)
        assert note is not None
        assert note.column == 3

    def test_hold_note(self) -> None:
        note = parse_hit_object("64,192,2000,128,0,3000:0:0:0:0:", 4)
        assert note is not None
        assert note.column == 0
        assert note.time == 2000
        assert note.is_hold is True
        assert note.end_time == 3000
        assert note.duration == 1000

    def test_7k_columns(self) -> None:
        note = parse_hit_object("438,192,1000,1,0,0:0:0:0:", 7)
        assert note is not None
        assert note.column == 5

    def test_invalid(self) -> None:
        assert parse_hit_object("", 4) is None
        assert parse_hit_object("abc", 4) is None


class TestBeatmapParser:
    def test_parse_full(self, sample_beatmap_path: Path) -> None:
        bm = parse_beatmap(sample_beatmap_path)

        assert bm.format_version == 14
        assert bm.mode == 3
        assert bm.is_mania is True
        assert bm.audio_filename == "audio.mp3"

        assert bm.metadata.title == "Test Song"
        assert bm.metadata.artist == "Test Artist"
        assert bm.metadata.creator == "TestMapper"
        assert bm.metadata.version == "Hard"

        assert bm.difficulty.circle_size == 4.0
        assert bm.column_count == 4

        assert len(bm.timing_points) == 2
        assert len(bm.notes) == 6
        assert bm.total_notes == 6
        assert bm.hold_notes == 1

    def test_notes_sorted(self, sample_beatmap_path: Path) -> None:
        bm = parse_beatmap(sample_beatmap_path)
        times = [n.time for n in bm.notes]
        assert times == sorted(times)

    def test_display_name(self, sample_beatmap_path: Path) -> None:
        bm = parse_beatmap(sample_beatmap_path)
        assert "Test Artist" in bm.display_name
        assert "Test Song" in bm.display_name
        assert "[Hard]" in bm.display_name

    def test_file_not_found(self) -> None:
        with pytest.raises(FileNotFoundError):
            parse_beatmap("/nonexistent/file.osu")

    def test_duration(self, sample_beatmap_path: Path) -> None:
        bm = parse_beatmap(sample_beatmap_path)
        assert bm.duration_ms > 0


class TestNote:
    def test_tap_duration_zero(self) -> None:
        note = Note(time=1000, column=0)
        assert note.duration == 0

    def test_hold_duration(self) -> None:
        note = Note(time=1000, column=0, end_time=2000, is_hold=True)
        assert note.duration == 1000
