"""Key simulation engine for osu!mania autoplayer.

Supports multiple backends:
- pynput (cross-platform)
- ctypes SendInput (Windows, lower latency)
"""

from __future__ import annotations

import platform
import time
from abc import ABC, abstractmethod
from typing import Any

DEFAULT_4K_KEYS = ["d", "f", "j", "k"]
DEFAULT_7K_KEYS = ["s", "d", "f", "space", "j", "k", "l"]
DEFAULT_5K_KEYS = ["d", "f", "space", "j", "k"]
DEFAULT_6K_KEYS = ["s", "d", "f", "j", "k", "l"]
DEFAULT_8K_KEYS = ["a", "s", "d", "f", "j", "k", "l", ";"]
DEFAULT_9K_KEYS = ["a", "s", "d", "f", "space", "j", "k", "l", ";"]

KEY_PRESETS: dict[int, list[str]] = {
    1: ["space"],
    2: ["f", "j"],
    3: ["f", "space", "j"],
    4: DEFAULT_4K_KEYS,
    5: DEFAULT_5K_KEYS,
    6: DEFAULT_6K_KEYS,
    7: DEFAULT_7K_KEYS,
    8: DEFAULT_8K_KEYS,
    9: DEFAULT_9K_KEYS,
}


class KeyBackend(ABC):
    @abstractmethod
    def press(self, key: str) -> None: ...

    @abstractmethod
    def release(self, key: str) -> None: ...

    @abstractmethod
    def cleanup(self) -> None: ...


class PynputBackend(KeyBackend):
    def __init__(self) -> None:
        from pynput.keyboard import Controller, Key

        self._controller = Controller()
        self._special_keys: dict[str, Any] = {
            "space": Key.space,
            "enter": Key.enter,
            "shift": Key.shift,
            "ctrl": Key.ctrl,
            "alt": Key.alt,
            "tab": Key.tab,
            "esc": Key.esc,
            "backspace": Key.backspace,
            "up": Key.up,
            "down": Key.down,
            "left": Key.left,
            "right": Key.right,
        }

    def _resolve_key(self, key: str) -> Any:
        if key in self._special_keys:
            return self._special_keys[key]
        return key

    def press(self, key: str) -> None:
        self._controller.press(self._resolve_key(key))

    def release(self, key: str) -> None:
        self._controller.release(self._resolve_key(key))

    def cleanup(self) -> None:
        pass


class WindowsSendInputBackend(KeyBackend):
    """Low-latency key simulation using Windows SendInput API."""

    VK_MAP: dict[str, int] = {
        "a": 0x41,
        "b": 0x42,
        "c": 0x43,
        "d": 0x44,
        "e": 0x45,
        "f": 0x46,
        "g": 0x47,
        "h": 0x48,
        "i": 0x49,
        "j": 0x4A,
        "k": 0x4B,
        "l": 0x4C,
        "m": 0x4D,
        "n": 0x4E,
        "o": 0x4F,
        "p": 0x50,
        "q": 0x51,
        "r": 0x52,
        "s": 0x53,
        "t": 0x54,
        "u": 0x55,
        "v": 0x56,
        "w": 0x57,
        "x": 0x58,
        "y": 0x59,
        "z": 0x5A,
        "0": 0x30,
        "1": 0x31,
        "2": 0x32,
        "3": 0x33,
        "4": 0x34,
        "5": 0x35,
        "6": 0x36,
        "7": 0x37,
        "8": 0x38,
        "9": 0x39,
        "space": 0x20,
        "enter": 0x0D,
        "esc": 0x1B,
        "tab": 0x09,
        "shift": 0xA0,
        "ctrl": 0xA2,
        "alt": 0xA4,
        "backspace": 0x08,
        "up": 0x26,
        "down": 0x28,
        "left": 0x25,
        "right": 0x27,
        ";": 0xBA,
        ",": 0xBC,
        ".": 0xBE,
        "/": 0xBF,
        "[": 0xDB,
        "]": 0xDD,
        "'": 0xDE,
    }

    def __init__(self) -> None:
        import ctypes
        from ctypes import wintypes

        self._ctypes = ctypes
        self._KEYEVENTF_KEYUP = 0x0002
        self._INPUT_KEYBOARD = 1

        class KEYBDINPUT(ctypes.Structure):
            _fields_ = [
                ("wVk", wintypes.WORD),
                ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
            ]

        class INPUT(ctypes.Structure):
            class _INPUT_UNION(ctypes.Union):
                _fields_ = [("ki", KEYBDINPUT)]

            _anonymous_ = ("_input",)
            _fields_ = [
                ("type", wintypes.DWORD),
                ("_input", _INPUT_UNION),
            ]

        self._INPUT = INPUT
        self._KEYBDINPUT = KEYBDINPUT

    def _send_key_event(self, vk: int, flags: int) -> None:
        inp = self._INPUT()
        inp.type = self._INPUT_KEYBOARD
        inp.ki = self._KEYBDINPUT(
            wVk=vk,
            wScan=0,
            dwFlags=flags,
            time=0,
            dwExtraInfo=self._ctypes.pointer(self._ctypes.c_ulong(0)),
        )
        self._ctypes.windll.user32.SendInput(
            1, self._ctypes.byref(inp), self._ctypes.sizeof(self._INPUT)
        )

    def press(self, key: str) -> None:
        vk = self.VK_MAP.get(key.lower())
        if vk is not None:
            self._send_key_event(vk, 0)

    def release(self, key: str) -> None:
        vk = self.VK_MAP.get(key.lower())
        if vk is not None:
            self._send_key_event(vk, self._KEYEVENTF_KEYUP)

    def cleanup(self) -> None:
        pass


class KeySimulator:
    """High-level key simulator with support for multiple backends."""

    def __init__(
        self,
        keys: list[str] | None = None,
        column_count: int = 4,
        backend: str = "auto",
    ) -> None:
        self._keys = keys or KEY_PRESETS.get(column_count, DEFAULT_4K_KEYS)
        self._backend = self._create_backend(backend)
        self._pressed: set[int] = set()

    @property
    def keys(self) -> list[str]:
        return self._keys

    @keys.setter
    def keys(self, value: list[str]) -> None:
        self.release_all()
        self._keys = value

    @property
    def column_count(self) -> int:
        return len(self._keys)

    def _create_backend(self, backend: str) -> KeyBackend:
        if backend == "auto":
            if platform.system() == "Windows":
                try:
                    return WindowsSendInputBackend()
                except (ImportError, AttributeError, OSError):
                    pass
            return PynputBackend()
        elif backend == "sendinput":
            return WindowsSendInputBackend()
        else:
            return PynputBackend()

    def press_column(self, column: int) -> None:
        if 0 <= column < len(self._keys):
            if column not in self._pressed:
                self._backend.press(self._keys[column])
                self._pressed.add(column)

    def release_column(self, column: int) -> None:
        if 0 <= column < len(self._keys):
            if column in self._pressed:
                self._backend.release(self._keys[column])
                self._pressed.discard(column)

    def release_all(self) -> None:
        for col in list(self._pressed):
            self.release_column(col)

    def tap_column(self, column: int, duration_ms: float = 20.0) -> None:
        self.press_column(column)
        time.sleep(duration_ms / 1000.0)
        self.release_column(column)

    def cleanup(self) -> None:
        self.release_all()
        self._backend.cleanup()
