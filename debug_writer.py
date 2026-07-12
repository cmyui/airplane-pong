import dataclasses
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from game import Arena, GameRules, GameState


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
