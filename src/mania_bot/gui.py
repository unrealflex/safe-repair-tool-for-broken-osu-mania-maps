"""Tkinter GUI for osu!mania autoplayer configuration and control."""

from __future__ import annotations

import logging
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any

from .autoplayer import AutoPlayer, PlayerState, PlayerStats
from .beatmap_parser import (
    Beatmap,
    find_beatmaps_in_directory,
    find_osu_songs_directory,
    parse_beatmap,
)
from .humanizer import PRESETS, Humanizer, HumanizerConfig
from .key_simulator import KEY_PRESETS, KeySimulator
from .process_manager import OsuProcess, find_osu_process

logger = logging.getLogger(__name__)

WINDOW_TITLE = "osu!mania Autoplayer"
WINDOW_SIZE = "700x620"


class AutoPlayerGUI:
    def __init__(self) -> None:
        self._root = tk.Tk()
        self._root.title(WINDOW_TITLE)
        self._root.geometry(WINDOW_SIZE)
        self._root.resizable(True, True)
        self._root.minsize(600, 550)

        self._humanizer = Humanizer()
        self._key_sim = KeySimulator()
        self._player = AutoPlayer(
            key_simulator=self._key_sim,
            humanizer=self._humanizer,
        )
        self._player.set_state_callback(self._on_state_change)
        self._player.set_progress_callback(self._on_progress)

        self._beatmap: Beatmap | None = None
        self._osu_process: OsuProcess | None = None

        self._build_ui()
        self._update_status("Ready - Load a beatmap to begin")

    def _build_ui(self) -> None:
        style = ttk.Style()
        style.configure("Header.TLabel", font=("Segoe UI", 14, "bold"))
        style.configure("Status.TLabel", font=("Segoe UI", 10))
        style.configure("Big.TButton", font=("Segoe UI", 11))

        main_frame = ttk.Frame(self._root, padding=10)
        main_frame.pack(fill=tk.BOTH, expand=True)

        self._build_header(main_frame)
        self._build_beatmap_section(main_frame)
        self._build_settings_section(main_frame)
        self._build_keybinds_section(main_frame)
        self._build_controls_section(main_frame)
        self._build_status_section(main_frame)

    def _build_header(self, parent: ttk.Frame) -> None:
        header = ttk.Frame(parent)
        header.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(header, text="osu!mania Autoplayer", style="Header.TLabel").pack(side=tk.LEFT)

        detect_btn = ttk.Button(header, text="Detect osu!", command=self._detect_osu)
        detect_btn.pack(side=tk.RIGHT, padx=5)

        self._osu_status_var = tk.StringVar(value="osu! not detected")
        ttk.Label(header, textvariable=self._osu_status_var).pack(side=tk.RIGHT, padx=5)

    def _build_beatmap_section(self, parent: ttk.Frame) -> None:
        frame = ttk.LabelFrame(parent, text="Beatmap", padding=8)
        frame.pack(fill=tk.X, pady=5)

        row1 = ttk.Frame(frame)
        row1.pack(fill=tk.X)

        self._beatmap_path_var = tk.StringVar(value="No beatmap loaded")
        ttk.Label(row1, textvariable=self._beatmap_path_var, wraplength=450).pack(
            side=tk.LEFT, fill=tk.X, expand=True
        )

        ttk.Button(row1, text="Browse...", command=self._browse_beatmap).pack(side=tk.RIGHT, padx=2)
        ttk.Button(row1, text="Songs Folder", command=self._browse_songs).pack(
            side=tk.RIGHT, padx=2
        )

        self._beatmap_info_var = tk.StringVar(value="")
        ttk.Label(frame, textvariable=self._beatmap_info_var, style="Status.TLabel").pack(
            fill=tk.X, pady=(5, 0)
        )

    def _build_settings_section(self, parent: ttk.Frame) -> None:
        frame = ttk.LabelFrame(parent, text="Settings", padding=8)
        frame.pack(fill=tk.X, pady=5)

        row1 = ttk.Frame(frame)
        row1.pack(fill=tk.X, pady=2)

        ttk.Label(row1, text="Humanization:").pack(side=tk.LEFT, padx=(0, 5))
        self._preset_var = tk.StringVar(value="subtle")
        preset_combo = ttk.Combobox(
            row1,
            textvariable=self._preset_var,
            values=list(PRESETS.keys()),
            state="readonly",
            width=12,
        )
        preset_combo.pack(side=tk.LEFT, padx=5)
        preset_combo.bind("<<ComboboxSelected>>", self._on_preset_change)

        ttk.Label(row1, text="Timing Offset (ms):").pack(side=tk.LEFT, padx=(20, 5))
        self._compensation_var = tk.IntVar(value=-20)
        comp_spin = ttk.Spinbox(
            row1,
            from_=-100,
            to=100,
            textvariable=self._compensation_var,
            width=6,
        )
        comp_spin.pack(side=tk.LEFT, padx=5)

        row2 = ttk.Frame(frame)
        row2.pack(fill=tk.X, pady=2)

        ttk.Label(row2, text="Timing Variance (ms):").pack(side=tk.LEFT, padx=(0, 5))
        self._variance_var = tk.DoubleVar(value=3.0)
        var_scale = ttk.Scale(
            row2,
            from_=0,
            to=30,
            variable=self._variance_var,
            orient=tk.HORIZONTAL,
            length=150,
        )
        var_scale.pack(side=tk.LEFT, padx=5)
        self._variance_label = ttk.Label(row2, text="3.0")
        self._variance_label.pack(side=tk.LEFT)
        self._variance_var.trace_add("write", self._on_variance_change)

        ttk.Label(row2, text="Start Delay (ms):").pack(side=tk.LEFT, padx=(20, 5))
        self._delay_var = tk.IntVar(value=0)
        delay_spin = ttk.Spinbox(
            row2,
            from_=0,
            to=10000,
            increment=100,
            textvariable=self._delay_var,
            width=6,
        )
        delay_spin.pack(side=tk.LEFT, padx=5)

    def _build_keybinds_section(self, parent: ttk.Frame) -> None:
        frame = ttk.LabelFrame(parent, text="Key Bindings", padding=8)
        frame.pack(fill=tk.X, pady=5)

        row = ttk.Frame(frame)
        row.pack(fill=tk.X)

        ttk.Label(row, text="Mode:").pack(side=tk.LEFT, padx=(0, 5))
        self._mode_var = tk.StringVar(value="4K")
        mode_combo = ttk.Combobox(
            row,
            textvariable=self._mode_var,
            values=["1K", "2K", "3K", "4K", "5K", "6K", "7K", "8K", "9K"],
            state="readonly",
            width=5,
        )
        mode_combo.pack(side=tk.LEFT, padx=5)
        mode_combo.bind("<<ComboboxSelected>>", self._on_mode_change)

        ttk.Label(row, text="Keys:").pack(side=tk.LEFT, padx=(15, 5))
        self._keys_var = tk.StringVar(value="d f j k")
        self._keys_entry = ttk.Entry(row, textvariable=self._keys_var, width=30)
        self._keys_entry.pack(side=tk.LEFT, padx=5)

        ttk.Button(row, text="Apply", command=self._apply_keys).pack(side=tk.LEFT, padx=5)
        ttk.Button(row, text="Reset", command=self._reset_keys).pack(side=tk.LEFT, padx=2)

    def _build_controls_section(self, parent: ttk.Frame) -> None:
        frame = ttk.Frame(parent, padding=(0, 10))
        frame.pack(fill=tk.X)

        self._start_btn = ttk.Button(
            frame, text="Start (F5)", command=self._toggle_play, style="Big.TButton", width=15
        )
        self._start_btn.pack(side=tk.LEFT, padx=5)

        self._pause_btn = ttk.Button(
            frame,
            text="Pause (F6)",
            command=self._toggle_pause,
            style="Big.TButton",
            width=12,
            state=tk.DISABLED,
        )
        self._pause_btn.pack(side=tk.LEFT, padx=5)

        self._stop_btn = ttk.Button(
            frame,
            text="Stop (F7)",
            command=self._stop,
            style="Big.TButton",
            width=12,
            state=tk.DISABLED,
        )
        self._stop_btn.pack(side=tk.LEFT, padx=5)

        self._root.bind("<F5>", lambda e: self._toggle_play())
        self._root.bind("<F6>", lambda e: self._toggle_pause())
        self._root.bind("<F7>", lambda e: self._stop())
        self._root.bind("<Escape>", lambda e: self._stop())

    def _build_status_section(self, parent: ttk.Frame) -> None:
        frame = ttk.LabelFrame(parent, text="Status", padding=8)
        frame.pack(fill=tk.X, pady=5, side=tk.BOTTOM)

        self._status_var = tk.StringVar(value="Ready")
        ttk.Label(frame, textvariable=self._status_var, style="Status.TLabel").pack(fill=tk.X)

        progress_frame = ttk.Frame(frame)
        progress_frame.pack(fill=tk.X, pady=(5, 0))

        self._progress_var = tk.DoubleVar(value=0)
        self._progress_bar = ttk.Progressbar(
            progress_frame, variable=self._progress_var, maximum=100
        )
        self._progress_bar.pack(fill=tk.X, side=tk.LEFT, expand=True, padx=(0, 10))

        self._progress_label = ttk.Label(progress_frame, text="0/0")
        self._progress_label.pack(side=tk.RIGHT)

    def _detect_osu(self) -> None:
        self._osu_process = find_osu_process()
        if self._osu_process:
            self._osu_status_var.set(f"osu! found (PID: {self._osu_process.pid})")
            self._update_status(f"osu! detected - PID {self._osu_process.pid}")
        else:
            self._osu_status_var.set("osu! not detected")
            self._update_status("osu! not found - start osu! first or load a beatmap manually")

    def _browse_beatmap(self) -> None:
        filepath = filedialog.askopenfilename(
            title="Select osu! Beatmap",
            filetypes=[("osu! Beatmap", "*.osu"), ("All Files", "*.*")],
        )
        if filepath:
            self._load_beatmap(filepath)

    def _browse_songs(self) -> None:
        songs_dir = find_osu_songs_directory()
        initial_dir = str(songs_dir) if songs_dir else ""

        directory = filedialog.askdirectory(
            title="Select Songs Folder",
            initialdir=initial_dir,
        )
        if directory:
            beatmaps = find_beatmaps_in_directory(directory)
            if beatmaps:
                self._show_beatmap_picker(beatmaps)
            else:
                messagebox.showinfo("No Beatmaps", "No .osu files found in the selected folder.")

    def _show_beatmap_picker(self, beatmaps: list[Path]) -> None:
        picker = tk.Toplevel(self._root)
        picker.title("Select Beatmap")
        picker.geometry("600x400")
        picker.transient(self._root)
        picker.grab_set()

        listbox = tk.Listbox(picker, font=("Segoe UI", 10))
        scrollbar = ttk.Scrollbar(picker, orient=tk.VERTICAL, command=listbox.yview)
        listbox.configure(yscrollcommand=scrollbar.set)

        for bm in beatmaps:
            listbox.insert(tk.END, f"{bm.parent.name} / {bm.name}")

        def on_select(event: Any = None) -> None:
            sel = listbox.curselection()
            if sel:
                self._load_beatmap(str(beatmaps[sel[0]]))
                picker.destroy()

        listbox.bind("<Double-Button-1>", on_select)
        ttk.Button(picker, text="Load", command=on_select).pack(side=tk.BOTTOM, pady=5)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)

    def _load_beatmap(self, filepath: str) -> None:
        try:
            beatmap = parse_beatmap(filepath)

            if not beatmap.is_mania:
                messagebox.showwarning(
                    "Not Mania",
                    f"This beatmap is not an osu!mania map (mode={beatmap.mode}).\n"
                    "The autoplayer is designed for mania mode (mode=3).",
                )

            self._beatmap = beatmap
            self._beatmap_path_var.set(Path(filepath).name)

            col_count = beatmap.column_count
            duration_s = beatmap.duration_ms / 1000
            info = (
                f"{beatmap.display_name}  |  "
                f"{col_count}K  |  "
                f"{beatmap.total_notes} notes ({beatmap.hold_notes} holds)  |  "
                f"{duration_s:.1f}s"
            )
            self._beatmap_info_var.set(info)

            self._mode_var.set(f"{col_count}K")
            preset_keys = KEY_PRESETS.get(col_count)
            if preset_keys:
                self._keys_var.set(" ".join(preset_keys))

            self._apply_keys()
            self._apply_settings()
            self._player.load_beatmap(beatmap)

            self._progress_var.set(0)
            self._progress_label.configure(text=f"0/{beatmap.total_notes}")
            self._update_status(f"Loaded: {beatmap.display_name}")

        except Exception as e:
            messagebox.showerror("Error", f"Failed to load beatmap:\n{e}")
            logger.error(f"Failed to load beatmap: {e}")

    def _apply_settings(self) -> None:
        preset_name = self._preset_var.get()
        config = PRESETS.get(preset_name)
        if config:
            config = HumanizerConfig(
                enabled=config.enabled,
                timing_variance_ms=self._variance_var.get(),
                hold_start_variance_ms=config.hold_start_variance_ms,
                hold_end_variance_ms=config.hold_end_variance_ms,
                tap_duration_min_ms=config.tap_duration_min_ms,
                tap_duration_max_ms=config.tap_duration_max_ms,
                early_bias=config.early_bias,
                density_scaling=config.density_scaling,
            )
        else:
            config = HumanizerConfig(
                timing_variance_ms=self._variance_var.get(),
            )

        self._humanizer.config = config
        self._player.compensation_ms = self._compensation_var.get()

    def _apply_keys(self) -> None:
        keys_str = self._keys_var.get().strip()
        keys = keys_str.split()
        if keys:
            self._key_sim.keys = keys

    def _reset_keys(self) -> None:
        mode_str = self._mode_var.get().replace("K", "")
        try:
            col_count = int(mode_str)
        except ValueError:
            col_count = 4
        preset = KEY_PRESETS.get(col_count, KEY_PRESETS[4])
        self._keys_var.set(" ".join(preset))
        self._apply_keys()

    def _on_preset_change(self, event: Any = None) -> None:
        preset_name = self._preset_var.get()
        config = PRESETS.get(preset_name)
        if config:
            self._variance_var.set(config.timing_variance_ms)

    def _on_mode_change(self, event: Any = None) -> None:
        self._reset_keys()

    def _on_variance_change(self, *args: Any) -> None:
        val = self._variance_var.get()
        self._variance_label.configure(text=f"{val:.1f}")

    def _toggle_play(self) -> None:
        if self._player.state == PlayerState.PLAYING:
            self._stop()
        elif self._beatmap:
            self._apply_settings()
            self._apply_keys()
            self._player.load_beatmap(self._beatmap)

            delay = self._delay_var.get()
            if delay > 0:
                self._update_status(f"Starting in {delay}ms...")
                self._root.after(delay, lambda: self._player.start())
            else:
                self._player.start()
        else:
            messagebox.showinfo("No Beatmap", "Please load a beatmap first.")

    def _toggle_pause(self) -> None:
        self._player.toggle_pause()

    def _stop(self) -> None:
        self._player.stop()
        self._update_status("Stopped")

    def _on_state_change(self, state: PlayerState) -> None:
        self._root.after(0, self._update_ui_state, state)

    def _update_ui_state(self, state: PlayerState) -> None:
        if state == PlayerState.PLAYING:
            self._start_btn.configure(text="Stop (F5)")
            self._pause_btn.configure(state=tk.NORMAL)
            self._stop_btn.configure(state=tk.NORMAL)
            self._update_status("Playing...")
        elif state == PlayerState.PAUSED:
            self._pause_btn.configure(text="Resume (F6)")
            self._update_status("Paused")
        elif state in (PlayerState.STOPPED, PlayerState.IDLE):
            self._start_btn.configure(text="Start (F5)")
            self._pause_btn.configure(text="Pause (F6)", state=tk.DISABLED)
            self._stop_btn.configure(state=tk.DISABLED)
            if state == PlayerState.IDLE:
                stats = self._player.stats
                self._update_status(
                    f"Finished - {stats.notes_played}/{stats.notes_total} notes played"
                )

    def _on_progress(self, stats: PlayerStats) -> None:
        self._root.after(0, self._update_progress, stats)

    def _update_progress(self, stats: PlayerStats) -> None:
        if stats.notes_total > 0:
            pct = (stats.notes_played / stats.notes_total) * 100
            self._progress_var.set(pct)
            self._progress_label.configure(text=f"{stats.notes_played}/{stats.notes_total}")

    def _update_status(self, message: str) -> None:
        self._status_var.set(message)

    def run(self) -> None:
        try:
            self._root.mainloop()
        finally:
            self._player.stop()
            self._key_sim.cleanup()
