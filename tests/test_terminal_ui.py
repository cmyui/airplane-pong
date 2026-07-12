import pytest

from game import Arena, FrameInput, GameRules, new_game
from terminal_ui import Viewport, controls_for_key, render_pixels


@pytest.mark.parametrize(
    ("key", "expected"),
    [
        ("a", FrameInput(left_movement=-1.0)),
        ("s", FrameInput(left_movement=1.0)),
        ("k", FrameInput(right_movement=-1.0)),
        ("l", FrameInput(right_movement=1.0)),
        (" ", FrameInput(start_requested=True)),
        ("x", FrameInput()),
        (None, FrameInput()),
    ],
)
def test_controls_for_key(key: str | None, expected: FrameInput) -> None:
    assert controls_for_key(key) == expected


def test_render_pixels_maps_logical_state_to_terminal_viewport() -> None:
    arena = Arena()
    state = new_game(arena, GameRules())
    viewport = Viewport(columns=80, rows=24)

    pixels = render_pixels(state, arena, viewport)

    assert len(pixels) == 24
    assert all(len(row) == 80 for row in pixels)
    assert sum(row.count("*") for row in pixels) == 1
    assert any("0 : 0" in row for row in pixels)
    assert any("Press SPACE to serve" in row for row in pixels)

    paddle_columns = {
        column
        for row in pixels
        for column, character in enumerate(row)
        if character == "="
    }
    assert paddle_columns == {2, 77}


def test_render_pixels_rejects_too_small_viewport() -> None:
    arena = Arena()
    state = new_game(arena, GameRules())

    with pytest.raises(ValueError, match="at least 6"):
        render_pixels(state, arena, Viewport(columns=5, rows=24))
