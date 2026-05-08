# osu!mania Autoplayer

A simple external autoplayer for [osu!mania](https://osu.ppy.sh/help/wiki/Game_Modes/osu!mania), inspired by [Maniac](https://github.com/fs-c/maniac).

![Python](https://img.shields.io/badge/python-3.9+-blue)
![License](https://img.shields.io/badge/license-MIT-green)

## Features

- **Beatmap parsing** — reads `.osu` files directly to extract note timings and columns
- **Supports all key modes** — 1K through 9K with sensible default keybindings
- **Humanization** — configurable timing variance, hold note jitter, and density-aware offsets to look more natural
- **Dual interface** — GUI (tkinter) for easy use, CLI for scripting
- **osu! process detection** — auto-detects running osu! instance
- **Low-latency input** — uses Windows `SendInput` API when available, falls back to pynput cross-platform
- **Single .exe** — builds into a standalone executable via PyInstaller

## Quick Start

### Download

Grab `ManiaBot.exe` from the [Releases](../../releases) page. No installation needed.

### Usage

1. **Download** `ManiaBot.exe`
2. **Open osu!** and navigate to a mania beatmap
3. **Run ManiaBot** — double-click the exe to launch the GUI
4. **Load a beatmap** — click "Browse..." and select a `.osu` file from your Songs folder
5. **Configure** — pick humanization preset, adjust timing offset, set keybinds
6. **Play** — press F5 or click "Start" right as the map begins

### GUI Controls

| Shortcut | Action |
|----------|--------|
| F5 | Start / Stop |
| F6 | Pause / Resume |
| F7 | Stop |
| Esc | Emergency stop |

### CLI Mode

```bash
# Play a beatmap with default settings
ManiaBot.exe -b "path/to/beatmap.osu"

# Play with natural humanization and 3s delay
ManiaBot.exe -b map.osu -H natural -d 3000

# Custom keybindings
ManiaBot.exe -b map.osu -k d,f,j,k

# See all options
ManiaBot.exe --help
```

## Humanization Presets

| Preset | Variance | Description |
|--------|----------|-------------|
| `perfect` | 0ms | Frame-perfect hits, no variance |
| `subtle` | 3ms | Nearly perfect, very slight jitter |
| `natural` | 8ms | Moderate variance, recommended |
| `sloppy` | 15ms | High variance, looks human |

## Default Keybindings

| Mode | Keys |
|------|------|
| 4K | `D F J K` |
| 5K | `D F Space J K` |
| 6K | `S D F J K L` |
| 7K | `S D F Space J K L` |

## Building from Source

### Requirements

- Python 3.9+
- pip

### Install & Run

```bash
# Clone
git clone https://github.com/yourusername/osu-mania-autoplayer.git
cd osu-mania-autoplayer

# Install dependencies
pip install -e ".[dev]"

# Run GUI
python -m mania_bot.main

# Run tests
pytest tests/ -v

# Lint
ruff check src/ tests/
```

### Build .exe

```bash
# Install build dependencies
pip install -e ".[build]"

# Build
python build.py

# Output: dist/ManiaBot.exe
```

Or use PyInstaller directly:

```bash
pyinstaller mania_bot.spec --clean
```

## How It Works

1. **Parses** the `.osu` beatmap file to extract note timings and column positions
2. **Builds** a schedule of key press/release actions sorted by time
3. **Applies** humanization offsets (timing variance, hold jitter) based on your preset
4. **Waits** for you to start, then uses a high-resolution timer to execute key actions
5. **Simulates** keypresses using `SendInput` (Windows) or `pynput` (cross-platform)

The timing engine uses `time.perf_counter_ns()` for sub-millisecond accuracy and busy-waits for the final few milliseconds before each note to minimize latency.

## Architecture

```
src/mania_bot/
├── main.py              # Entry point, CLI argument parsing
├── gui.py               # Tkinter GUI
├── beatmap_parser.py    # .osu file parser
├── autoplayer.py        # Core playback engine
├── humanizer.py         # Timing humanization
├── key_simulator.py     # Key input backends
└── process_manager.py   # osu! process detection
```

## License

MIT
