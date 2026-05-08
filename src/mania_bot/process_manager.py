"""osu! process detection and memory reading for game time synchronization."""

from __future__ import annotations

import platform
import struct
from dataclasses import dataclass
from pathlib import Path

import psutil


@dataclass
class OsuProcess:
    pid: int
    name: str
    exe_path: str
    songs_path: str | None = None
    window_title: str = ""


def find_osu_process() -> OsuProcess | None:
    for proc in psutil.process_iter(["pid", "name", "exe"]):
        try:
            name = proc.info["name"] or ""
            if name.lower() in ("osu!.exe", "osu!", "osu!lazer"):
                exe_path = proc.info["exe"] or ""
                songs_path = _find_songs_from_exe(exe_path)
                return OsuProcess(
                    pid=proc.info["pid"],
                    name=name,
                    exe_path=exe_path,
                    songs_path=songs_path,
                )
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    return None


def _find_songs_from_exe(exe_path: str) -> str | None:
    if not exe_path:
        return None
    osu_dir = Path(exe_path).parent
    songs_dir = osu_dir / "Songs"
    if songs_dir.is_dir():
        return str(songs_dir)
    return None


class MemoryReader:
    """Reads game time from osu! process memory.

    On Windows, uses ctypes to read process memory.
    On Linux, reads from /proc/{pid}/mem.
    """

    def __init__(self, pid: int) -> None:
        self.pid = pid
        self._system = platform.system()
        self._handle: int | None = None
        self._time_address: int | None = None

    def open(self) -> bool:
        if self._system == "Windows":
            return self._open_windows()
        elif self._system == "Linux":
            return self._open_linux()
        return False

    def close(self) -> None:
        if self._system == "Windows" and self._handle is not None:
            self._close_windows()
        self._handle = None

    def read_game_time(self) -> int | None:
        if self._time_address is None:
            return None

        if self._system == "Windows":
            return self._read_int_windows(self._time_address)
        elif self._system == "Linux":
            return self._read_int_linux(self._time_address)
        return None

    def set_time_address(self, address: int) -> None:
        self._time_address = address

    def find_time_address(self) -> int | None:
        """Attempt to find the audio time address by scanning memory regions.

        This is a simplified version. The actual address varies by osu! version.
        Users may need to provide the address manually or use a signature scan.
        """
        return self._time_address

    def _open_windows(self) -> bool:
        try:
            import ctypes

            PROCESS_VM_READ = 0x0010
            PROCESS_QUERY_INFORMATION = 0x0400
            kernel32 = ctypes.windll.kernel32
            self._handle = kernel32.OpenProcess(
                PROCESS_VM_READ | PROCESS_QUERY_INFORMATION, False, self.pid
            )
            return self._handle is not None and self._handle != 0
        except (ImportError, AttributeError, OSError):
            return False

    def _close_windows(self) -> None:
        try:
            import ctypes

            if self._handle:
                ctypes.windll.kernel32.CloseHandle(self._handle)
        except (ImportError, AttributeError, OSError):
            pass

    def _read_int_windows(self, address: int) -> int | None:
        try:
            import ctypes

            buffer = ctypes.c_int()
            bytes_read = ctypes.c_size_t()
            result = ctypes.windll.kernel32.ReadProcessMemory(
                self._handle,
                ctypes.c_void_p(address),
                ctypes.byref(buffer),
                4,
                ctypes.byref(bytes_read),
            )
            if result and bytes_read.value == 4:
                return buffer.value
        except (ImportError, AttributeError, OSError):
            pass
        return None

    def _open_linux(self) -> bool:
        try:
            mem_path = Path(f"/proc/{self.pid}/mem")
            return mem_path.exists()
        except OSError:
            return False

    def _read_int_linux(self, address: int) -> int | None:
        try:
            with open(f"/proc/{self.pid}/mem", "rb") as f:
                f.seek(address)
                data = f.read(4)
                if len(data) == 4:
                    return struct.unpack("<i", data)[0]
        except (OSError, struct.error):
            pass
        return None


def get_window_title(pid: int) -> str | None:
    system = platform.system()
    if system == "Windows":
        return _get_window_title_windows(pid)
    elif system == "Linux":
        return _get_window_title_linux(pid)
    return None


def _get_window_title_windows(pid: int) -> str | None:
    try:
        import ctypes
        from ctypes import wintypes

        titles: list[str] = []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def enum_callback(hwnd: int, lparam: int) -> bool:
            window_pid = wintypes.DWORD()
            ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(window_pid))
            if window_pid.value == pid:
                length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buf = ctypes.create_unicode_buffer(length + 1)
                    ctypes.windll.user32.GetWindowTextW(hwnd, buf, length + 1)
                    titles.append(buf.value)
            return True

        ctypes.windll.user32.EnumWindows(enum_callback, 0)
        for title in titles:
            if "osu!" in title.lower():
                return title
        return titles[0] if titles else None
    except (ImportError, AttributeError, OSError):
        return None


def _get_window_title_linux(pid: int) -> str | None:
    try:
        import subprocess

        result = subprocess.run(
            ["xdotool", "search", "--pid", str(pid), "--name", ""],
            capture_output=True,
            text=True,
            timeout=5,
        )
        window_ids = result.stdout.strip().split("\n")
        for wid in window_ids:
            if wid:
                name_result = subprocess.run(
                    ["xdotool", "getwindowname", wid],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                title = name_result.stdout.strip()
                if title:
                    return title
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        pass
    return None


def extract_beatmap_from_title(title: str) -> str | None:
    """Extract the beatmap folder/file info from osu! window title.

    osu! window title format: "osu! - Artist - Title [Difficulty]"
    """
    if not title:
        return None
    prefix = "osu!  - "
    if prefix in title:
        return title.split(prefix, 1)[1]
    prefix2 = "osu! - "
    if prefix2 in title:
        return title.split(prefix2, 1)[1]
    return None
