#!/usr/bin/env python3
import dataclasses
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from game import (
    Arena,
    FrameInput,
    GameRules,
    GameState,
    new_game,
    reset_round,
    step_game,
)
from terminal_ui import TerminalController, TerminalRenderer, terminal_session


TARGET_FPS = 60
DELTA_TIME = 1 / TARGET_FPS
DEBUG = True
ARENA = Arena()
RULES = GameRules()


class Controller(Protocol):
    def poll(self) -> FrameInput: ...


class Renderer(Protocol):
    def render(self, game_state: GameState, arena: Arena) -> None: ...


class DebugWriter(Protocol):
    def write(
        self,
        game_state: GameState,
        arena: Arena,
        rules: GameRules,
    ) -> None: ...


@dataclass(frozen=True)
class JsonDebugWriter:
    path: Path

    def write(
        self,
        game_state: GameState,
        arena: Arena,
        rules: GameRules,
    ) -> None:
        file_data = {
            "game_state": dataclasses.asdict(game_state),
            "arena": dataclasses.asdict(arena),
            "rules": dataclasses.asdict(rules),
        }
        with self.path.open("w") as debug_file:
            json.dump(file_data, debug_file, indent=2)


def run_game(
    controller: Controller,
    renderer: Renderer,
    arena: Arena,
    rules: GameRules,
    delta_time: float,
    debug_writer: DebugWriter | None = None,
) -> None:
    game_state = new_game(arena, rules)

    while True:
        frame_start = time.perf_counter()

        event = step_game(
            game_state,
            arena,
            controller.poll(),
            delta_time,
            rules,
        )
        if event is not None:
            game_state = reset_round(game_state, arena, rules)

        if debug_writer is not None:
            debug_writer.write(game_state, arena, rules)
        renderer.render(game_state, arena)

        remaining = delta_time - (time.perf_counter() - frame_start)
        if remaining > 0:
            time.sleep(remaining)


def main() -> int:
    controller = TerminalController()
    renderer = TerminalRenderer()
    debug_writer = JsonDebugWriter(Path("debug_file.json")) if DEBUG else None

    try:
        with terminal_session():
            run_game(
                controller,
                renderer,
                ARENA,
                RULES,
                DELTA_TIME,
                debug_writer,
            )
    except (KeyboardInterrupt, EOFError):
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
