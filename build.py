#!/usr/bin/env python3
"""Build script to create a single .exe using PyInstaller."""

import subprocess
import sys
from pathlib import Path


def main() -> int:
    root = Path(__file__).parent

    print("=== osu!mania Autoplayer Build ===")
    print()

    # Check PyInstaller is installed
    try:
        import PyInstaller
        print(f"PyInstaller version: {PyInstaller.__version__}")
    except ImportError:
        print("PyInstaller not found. Installing...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])

    spec_file = root / "mania_bot.spec"

    print(f"Building from spec: {spec_file}")
    print()

    result = subprocess.run(
        [
            sys.executable, "-m", "PyInstaller",
            str(spec_file),
            "--clean",
            "--distpath", str(root / "dist"),
            "--workpath", str(root / "build"),
        ],
        cwd=str(root),
    )

    if result.returncode == 0:
        exe_path = root / "dist" / "ManiaBot.exe"
        if exe_path.exists():
            size_mb = exe_path.stat().st_size / (1024 * 1024)
            print()
            print(f"Build successful!")
            print(f"Output: {exe_path}")
            print(f"Size: {size_mb:.1f} MB")
        else:
            # On Linux the output won't have .exe extension
            exe_path_linux = root / "dist" / "ManiaBot"
            if exe_path_linux.exists():
                size_mb = exe_path_linux.stat().st_size / (1024 * 1024)
                print()
                print(f"Build successful!")
                print(f"Output: {exe_path_linux}")
                print(f"Size: {size_mb:.1f} MB")
                print("Note: Run on Windows to get a .exe")
    else:
        print("Build failed!")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
