"""Parser for osu! beatmap (.osu) files with focus on mania mode."""

from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass, field
from enum import IntEnum
from pathlib import Path


class HitObjectType(IntEnum):
    CIRCLE = 1
    SLIDER = 2
    SPINNER = 8
    MANIA_HOLD = 128


@dataclass
class TimingPoint:
    time: int
    beat_length: float
    meter: int = 4
    sample_set: int = 0
    sample_index: int = 0
    volume: int = 100
    uninherited: bool = True
    effects: int = 0

    @property
    def bpm(self) -> float:
        if self.uninherited and self.beat_length > 0:
            return 60000.0 / self.beat_length
        return 0.0

    @property
    def slider_velocity_multiplier(self) -> float:
        if not self.uninherited and self.beat_length < 0:
            return -100.0 / self.beat_length
        return 1.0


@dataclass
class Note:
    time: int
    column: int
    end_time: int = 0
    is_hold: bool = False

    @property
    def duration(self) -> int:
        return self.end_time - self.time if self.is_hold else 0


@dataclass
class BeatmapMetadata:
    title: str = ""
    title_unicode: str = ""
    artist: str = ""
    artist_unicode: str = ""
    creator: str = ""
    version: str = ""
    beatmap_id: int = 0
    beatmap_set_id: int = 0


@dataclass
class BeatmapDifficulty:
    hp_drain_rate: float = 5.0
    circle_size: float = 4.0
    overall_difficulty: float = 5.0
    approach_rate: float = 5.0
    slider_multiplier: float = 1.4
    slider_tick_rate: float = 1.0


@dataclass
class Beatmap:
    format_version: int = 14
    audio_filename: str = ""
    audio_lead_in: int = 0
    mode: int = 0
    metadata: BeatmapMetadata = field(default_factory=BeatmapMetadata)
    difficulty: BeatmapDifficulty = field(default_factory=BeatmapDifficulty)
    timing_points: list[TimingPoint] = field(default_factory=list)
    notes: list[Note] = field(default_factory=list)

    @property
    def column_count(self) -> int:
        return int(self.difficulty.circle_size)

    @property
    def is_mania(self) -> bool:
        return self.mode == 3

    @property
    def display_name(self) -> str:
        parts = []
        if self.metadata.artist:
            parts.append(self.metadata.artist)
        if self.metadata.title:
            parts.append(self.metadata.title)
        name = " - ".join(parts)
        if self.metadata.version:
            name += f" [{self.metadata.version}]"
        return name or "Unknown Beatmap"

    @property
    def total_notes(self) -> int:
        return len(self.notes)

    @property
    def hold_notes(self) -> int:
        return sum(1 for n in self.notes if n.is_hold)

    @property
    def duration_ms(self) -> int:
        if not self.notes:
            return 0
        last_time = max(n.end_time if n.is_hold else n.time for n in self.notes)
        first_time = min(n.time for n in self.notes)
        return last_time - first_time


def _parse_key_value(line: str, separator: str = ":") -> tuple[str, str]:
    idx = line.find(separator)
    if idx == -1:
        return line.strip(), ""
    key = line[:idx].strip()
    value = line[idx + len(separator) :].strip()
    return key, value


def _x_to_column(x: int, column_count: int) -> int:
    return math.floor(x * column_count / 512)


def parse_timing_point(line: str) -> TimingPoint | None:
    parts = line.strip().split(",")
    if len(parts) < 2:
        return None

    try:
        time = int(float(parts[0]))
        beat_length = float(parts[1])
        meter = int(parts[2]) if len(parts) > 2 else 4
        sample_set = int(parts[3]) if len(parts) > 3 else 0
        sample_index = int(parts[4]) if len(parts) > 4 else 0
        volume = int(parts[5]) if len(parts) > 5 else 100
        uninherited = bool(int(parts[6])) if len(parts) > 6 else True
        effects = int(parts[7]) if len(parts) > 7 else 0

        return TimingPoint(
            time=time,
            beat_length=beat_length,
            meter=meter,
            sample_set=sample_set,
            sample_index=sample_index,
            volume=volume,
            uninherited=uninherited,
            effects=effects,
        )
    except (ValueError, IndexError):
        return None


def parse_hit_object(line: str, column_count: int) -> Note | None:
    parts = line.strip().split(",")
    if len(parts) < 4:
        return None

    try:
        x = int(parts[0])
        time = int(parts[2])
        obj_type = int(parts[3])
        column = _x_to_column(x, column_count)

        is_hold = bool(obj_type & HitObjectType.MANIA_HOLD)

        end_time = 0
        if is_hold and len(parts) >= 6:
            extras = parts[5].split(":")
            if extras[0]:
                end_time = int(extras[0])

        return Note(
            time=time,
            column=column,
            end_time=end_time,
            is_hold=is_hold,
        )
    except (ValueError, IndexError):
        return None


def parse_beatmap(filepath: str | Path) -> Beatmap:
    filepath = Path(filepath)
    if not filepath.exists():
        raise FileNotFoundError(f"Beatmap file not found: {filepath}")

    beatmap = Beatmap()
    current_section = ""

    with open(filepath, "r", encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()

            if not line or line.startswith("//"):
                continue

            version_match = re.match(r"osu file format v(\d+)", line)
            if version_match:
                beatmap.format_version = int(version_match.group(1))
                continue

            section_match = re.match(r"^\[(\w+)\]$", line)
            if section_match:
                current_section = section_match.group(1)
                continue

            if current_section == "General":
                key, value = _parse_key_value(line, ":")
                if key == "AudioFilename":
                    beatmap.audio_filename = value
                elif key == "AudioLeadIn":
                    beatmap.audio_lead_in = int(value)
                elif key == "Mode":
                    beatmap.mode = int(value)

            elif current_section == "Metadata":
                key, value = _parse_key_value(line, ":")
                if key == "Title":
                    beatmap.metadata.title = value
                elif key == "TitleUnicode":
                    beatmap.metadata.title_unicode = value
                elif key == "Artist":
                    beatmap.metadata.artist = value
                elif key == "ArtistUnicode":
                    beatmap.metadata.artist_unicode = value
                elif key == "Creator":
                    beatmap.metadata.creator = value
                elif key == "Version":
                    beatmap.metadata.version = value
                elif key == "BeatmapID":
                    beatmap.metadata.beatmap_id = int(value)
                elif key == "BeatmapSetID":
                    beatmap.metadata.beatmap_set_id = int(value)

            elif current_section == "Difficulty":
                key, value = _parse_key_value(line, ":")
                if key == "HPDrainRate":
                    beatmap.difficulty.hp_drain_rate = float(value)
                elif key == "CircleSize":
                    beatmap.difficulty.circle_size = float(value)
                elif key == "OverallDifficulty":
                    beatmap.difficulty.overall_difficulty = float(value)
                elif key == "ApproachRate":
                    beatmap.difficulty.approach_rate = float(value)
                elif key == "SliderMultiplier":
                    beatmap.difficulty.slider_multiplier = float(value)
                elif key == "SliderTickRate":
                    beatmap.difficulty.slider_tick_rate = float(value)

            elif current_section == "TimingPoints":
                tp = parse_timing_point(line)
                if tp is not None:
                    beatmap.timing_points.append(tp)

            elif current_section == "HitObjects":
                note = parse_hit_object(line, beatmap.column_count)
                if note is not None:
                    beatmap.notes.append(note)

    beatmap.notes.sort(key=lambda n: (n.time, n.column))
    return beatmap


def find_beatmaps_in_directory(directory: str | Path) -> list[Path]:
    directory = Path(directory)
    if not directory.is_dir():
        return []
    return sorted(directory.rglob("*.osu"))


def find_osu_songs_directory() -> Path | None:
    possible_paths = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "osu!" / "Songs",
        Path(os.environ.get("APPDATA", "")) / "osu!" / "Songs",
        Path.home() / "AppData" / "Local" / "osu!" / "Songs",
        Path.home() / ".osu" / "Songs",
        Path("/usr/share/osu/Songs"),
    ]

    for path in possible_paths:
        if path.is_dir():
            return path
    return None
