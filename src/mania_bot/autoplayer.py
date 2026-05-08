"""Core autoplayer engine for osu!mania."""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass
from enum import Enum, auto

from .beatmap_parser import Beatmap
from .humanizer import Humanizer
from .key_simulator import KeySimulator

logger = logging.getLogger(__name__)


class PlayerState(Enum):
    IDLE = auto()
    WAITING = auto()
    PLAYING = auto()
    PAUSED = auto()
    STOPPED = auto()


@dataclass
class PlayAction:
    """A scheduled key action."""

    time: int
    column: int
    press: bool
    note_index: int


@dataclass
class PlayerStats:
    notes_played: int = 0
    notes_total: int = 0
    hold_notes_played: int = 0
    start_time: float = 0.0
    elapsed_ms: int = 0


class AutoPlayer:
    """Main autoplayer engine that synchronizes note playback with game timing."""

    TIMING_COMPENSATION_MS = -20

    def __init__(
        self,
        key_simulator: KeySimulator | None = None,
        humanizer: Humanizer | None = None,
        compensation_ms: int = -20,
    ) -> None:
        self._keys = key_simulator or KeySimulator()
        self._humanizer = humanizer or Humanizer()
        self._compensation_ms = compensation_ms

        self._state = PlayerState.IDLE
        self._beatmap: Beatmap | None = None
        self._actions: list[PlayAction] = []
        self._action_index = 0

        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._pause_event.set()

        self._stats = PlayerStats()
        self._state_callback: callable | None = None
        self._progress_callback: callable | None = None

        self._time_source: callable | None = None
        self._start_time_ns: int = 0
        self._offset_ms: int = 0

    @property
    def state(self) -> PlayerState:
        return self._state

    @property
    def stats(self) -> PlayerStats:
        return self._stats

    @property
    def beatmap(self) -> Beatmap | None:
        return self._beatmap

    @property
    def compensation_ms(self) -> int:
        return self._compensation_ms

    @compensation_ms.setter
    def compensation_ms(self, value: int) -> None:
        self._compensation_ms = value

    def set_state_callback(self, callback: callable) -> None:
        self._state_callback = callback

    def set_progress_callback(self, callback: callable) -> None:
        self._progress_callback = callback

    def set_time_source(self, time_source: callable) -> None:
        """Set an external time source (e.g., memory reader).

        The callable should return the current game time in milliseconds,
        or None if not available.
        """
        self._time_source = time_source

    def load_beatmap(self, beatmap: Beatmap) -> None:
        if self._state == PlayerState.PLAYING:
            self.stop()

        self._beatmap = beatmap
        self._keys.keys = self._keys.keys  # keep current if set
        if len(self._keys.keys) != beatmap.column_count:
            from .key_simulator import KEY_PRESETS

            self._keys = KeySimulator(
                keys=KEY_PRESETS.get(beatmap.column_count),
                column_count=beatmap.column_count,
            )

        self._build_actions()
        self._state = PlayerState.IDLE
        self._notify_state()

    def _build_actions(self) -> None:
        if not self._beatmap:
            return

        self._actions = []
        all_times = [n.time for n in self._beatmap.notes]

        for i, note in enumerate(self._beatmap.notes):
            density = self._humanizer.calculate_density(note.time, all_times)

            if note.is_hold:
                press_time = self._humanizer.offset_hold_start(note.time, density)
                release_time = self._humanizer.offset_hold_end(note.end_time)
                if release_time <= press_time:
                    release_time = press_time + 20

                self._actions.append(
                    PlayAction(
                        time=press_time + self._compensation_ms,
                        column=note.column,
                        press=True,
                        note_index=i,
                    )
                )
                self._actions.append(
                    PlayAction(
                        time=release_time + self._compensation_ms,
                        column=note.column,
                        press=False,
                        note_index=i,
                    )
                )
            else:
                tap_time = self._humanizer.offset_tap_time(note.time, density)
                tap_duration = self._humanizer.get_tap_duration()

                self._actions.append(
                    PlayAction(
                        time=tap_time + self._compensation_ms,
                        column=note.column,
                        press=True,
                        note_index=i,
                    )
                )
                self._actions.append(
                    PlayAction(
                        time=int(tap_time + tap_duration) + self._compensation_ms,
                        column=note.column,
                        press=False,
                        note_index=i,
                    )
                )

        self._actions.sort(key=lambda a: (a.time, not a.press))

        self._stats = PlayerStats(
            notes_total=len(self._beatmap.notes),
        )

    def start(self, offset_ms: int = 0) -> None:
        if self._state == PlayerState.PLAYING:
            return
        if not self._beatmap or not self._actions:
            logger.warning("No beatmap loaded or no actions to play")
            return

        self._offset_ms = offset_ms
        self._action_index = 0
        self._stop_event.clear()
        self._pause_event.set()
        self._stats.notes_played = 0
        self._stats.hold_notes_played = 0
        self._stats.start_time = time.time()
        self._start_time_ns = time.perf_counter_ns()

        self._state = PlayerState.PLAYING
        self._notify_state()

        self._thread = threading.Thread(target=self._play_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        self._pause_event.set()
        self._keys.release_all()

        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)

        self._state = PlayerState.STOPPED
        self._notify_state()

    def pause(self) -> None:
        if self._state == PlayerState.PLAYING:
            self._pause_event.clear()
            self._keys.release_all()
            self._state = PlayerState.PAUSED
            self._notify_state()

    def resume(self) -> None:
        if self._state == PlayerState.PAUSED:
            self._start_time_ns = time.perf_counter_ns() - (self._get_current_time_ms() * 1_000_000)
            self._pause_event.set()
            self._state = PlayerState.PLAYING
            self._notify_state()

    def toggle_pause(self) -> None:
        if self._state == PlayerState.PLAYING:
            self.pause()
        elif self._state == PlayerState.PAUSED:
            self.resume()

    def _get_current_time_ms(self) -> int:
        if self._time_source:
            ext_time = self._time_source()
            if ext_time is not None:
                return ext_time

        elapsed_ns = time.perf_counter_ns() - self._start_time_ns
        return int(elapsed_ns / 1_000_000) + self._offset_ms

    def _play_loop(self) -> None:
        try:
            logger.info("Autoplayer started")

            while self._action_index < len(self._actions):
                if self._stop_event.is_set():
                    break

                self._pause_event.wait()
                if self._stop_event.is_set():
                    break

                action = self._actions[self._action_index]
                current_time = self._get_current_time_ms()

                wait_ms = action.time - current_time
                if wait_ms > 0:
                    if wait_ms > 5:
                        sleep_time = (wait_ms - 2) / 1000.0
                        if sleep_time > 0:
                            if self._stop_event.wait(timeout=sleep_time):
                                break

                    while self._get_current_time_ms() < action.time:
                        if self._stop_event.is_set():
                            break

                if self._stop_event.is_set():
                    break

                if action.press:
                    self._keys.press_column(action.column)
                else:
                    self._keys.release_column(action.column)

                if action.press:
                    note = self._beatmap.notes[action.note_index]
                    if note.is_hold:
                        self._stats.hold_notes_played += 1
                    self._stats.notes_played += 1

                self._action_index += 1
                self._stats.elapsed_ms = self._get_current_time_ms()

                if self._progress_callback and self._action_index % 10 == 0:
                    self._progress_callback(self._stats)

        except Exception as e:
            logger.error(f"Error in play loop: {e}")
        finally:
            self._keys.release_all()
            if not self._stop_event.is_set():
                self._state = PlayerState.IDLE
            self._notify_state()
            if self._progress_callback:
                self._progress_callback(self._stats)
            logger.info(
                f"Autoplayer finished: {self._stats.notes_played}/{self._stats.notes_total} notes"
            )

    def _notify_state(self) -> None:
        if self._state_callback:
            try:
                self._state_callback(self._state)
            except Exception:
                pass
