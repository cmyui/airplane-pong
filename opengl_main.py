#!/usr/bin/env python3
from pathlib import Path

import pyglet

from debug_writer import JsonDebugWriter
from game import Arena, GameRules
from pyglet_ui import PygletGameWindow, TARGET_FPS


DEBUG = True


def main() -> int:
    debug_writer = JsonDebugWriter(Path("debug_file.json")) if DEBUG else None
    PygletGameWindow(Arena(), GameRules(), debug_writer)
    pyglet.app.run(1 / TARGET_FPS)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
