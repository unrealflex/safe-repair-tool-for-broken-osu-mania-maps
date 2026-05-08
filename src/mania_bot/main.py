"""Entry point for the osu!mania autoplayer."""

from __future__ import annotations

import argparse
import logging
import sys
import time

from .autoplayer import AutoPlayer
from .beatmap_parser import parse_beatmap
from .humanizer import PRESETS, Humanizer
from .key_simulator import KEY_PRESETS, KeySimulator


def setup_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def run_cli(args: argparse.Namespace) -> int:
    beatmap = parse_beatmap(args.beatmap)

    if not beatmap.is_mania:
        logging.warning(f"Beatmap mode is {beatmap.mode}, not mania (3). Proceeding anyway.")

    col_count = beatmap.column_count
    logging.info(f"Loaded: {beatmap.display_name}")
    logging.info(f"Mode: {col_count}K | Notes: {beatmap.total_notes} | Holds: {beatmap.hold_notes}")

    keys = args.keys.split(",") if args.keys else KEY_PRESETS.get(col_count)
    key_sim = KeySimulator(keys=keys, column_count=col_count)
    logging.info(f"Keys: {' '.join(key_sim.keys)}")

    preset_name = args.humanization
    humanizer_config = PRESETS.get(preset_name)
    if humanizer_config is None:
        logging.warning(f"Unknown preset '{preset_name}', using 'subtle'")
        humanizer_config = PRESETS["subtle"]
    humanizer = Humanizer(humanizer_config)
    logging.info(f"Humanization: {preset_name}")

    player = AutoPlayer(
        key_simulator=key_sim,
        humanizer=humanizer,
        compensation_ms=args.compensation,
    )
    player.load_beatmap(beatmap)

    delay = args.delay
    if delay > 0:
        logging.info(f"Starting in {delay / 1000:.1f} seconds...")
        time.sleep(delay / 1000.0)

    logging.info("Starting autoplayer - press Ctrl+C to stop")

    try:
        player.start()
        while player.state.name == "PLAYING":
            time.sleep(0.1)
    except KeyboardInterrupt:
        logging.info("Interrupted by user")
    finally:
        player.stop()
        key_sim.cleanup()

    stats = player.stats
    logging.info(f"Done: {stats.notes_played}/{stats.notes_total} notes played")
    return 0


def run_gui() -> int:
    from .gui import AutoPlayerGUI

    app = AutoPlayerGUI()
    app.run()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="osu!mania Autoplayer - inspired by Maniac",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s                          Launch GUI
  %(prog)s -b map.osu               Play a beatmap (CLI mode)
  %(prog)s -b map.osu -H natural    Play with natural humanization
  %(prog)s -b map.osu -k d,f,j,k    Play with custom keys
  %(prog)s -b map.osu -d 3000       Start after 3 second delay

Humanization presets:
  perfect  - No humanization (frame-perfect hits)
  subtle   - Very slight variance (3ms)
  natural  - Moderate variance (8ms), recommended
  sloppy   - High variance (15ms), looks human-like
        """,
    )

    parser.add_argument(
        "-b",
        "--beatmap",
        help="Path to .osu beatmap file (CLI mode)",
    )
    parser.add_argument(
        "-k",
        "--keys",
        help="Comma-separated key bindings (e.g., d,f,j,k)",
    )
    parser.add_argument(
        "-H",
        "--humanization",
        default="subtle",
        choices=list(PRESETS.keys()),
        help="Humanization preset (default: subtle)",
    )
    parser.add_argument(
        "-c",
        "--compensation",
        type=int,
        default=-20,
        help="Timing compensation in ms (default: -20)",
    )
    parser.add_argument(
        "-d",
        "--delay",
        type=int,
        default=0,
        help="Start delay in ms (default: 0)",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable verbose logging",
    )
    parser.add_argument(
        "--no-gui",
        action="store_true",
        help="Force CLI mode even without -b",
    )

    args = parser.parse_args()
    setup_logging(args.verbose)

    if args.beatmap:
        return run_cli(args)
    else:
        return run_gui()


if __name__ == "__main__":
    sys.exit(main())
