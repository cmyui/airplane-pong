import json

from game import Arena, GameRules, new_game
from debug_writer import JsonDebugWriter


def test_json_debug_writer_serializes_composed_game_state(tmp_path) -> None:
    arena = Arena()
    rules = GameRules()
    state = new_game(arena, rules)
    debug_path = tmp_path / "debug.json"

    JsonDebugWriter(debug_path).write(state, arena, rules)

    debug_data = json.loads(debug_path.read_text())
    assert debug_data["game_state"]["score"] == {"left": 0, "right": 0}
    assert debug_data["game_state"]["phase"] == "serving"
    assert debug_data["arena"] == {"width": 100.0, "height": 60.0}
    assert debug_data["rules"]["ball_speed"] == 100.0
