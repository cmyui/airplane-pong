from collections import defaultdict

import pytest

pyglet = pytest.importorskip("pyglet")
pyglet.options["shadow_window"] = False

from pyglet.window import key  # noqa: E402

from game import Arena, FrameInput  # noqa: E402
from pyglet_ui import Projection, controls_for_key_state  # noqa: E402


def test_projection_preserves_aspect_ratio_with_letterboxing() -> None:
    projection = Projection.for_viewport(Arena(), width=1200, height=600)

    assert projection.scale == 10
    assert projection.horizontal_offset == 100
    assert projection.vertical_offset == 0
    assert projection.point(50, 30) == (600, 300)
    assert projection.point(0, 0) == (100, 600)
    assert projection.point(100, 60) == (1100, 0)


@pytest.mark.parametrize(
    ("pressed", "expected"),
    [
        ({key.A}, FrameInput(left_movement=-1.0)),
        ({key.S}, FrameInput(left_movement=1.0)),
        ({key.K}, FrameInput(right_movement=-1.0)),
        ({key.L}, FrameInput(right_movement=1.0)),
        (
            {key.A, key.L},
            FrameInput(left_movement=-1.0, right_movement=1.0),
        ),
    ],
)
def test_controls_support_held_and_simultaneous_keys(
    pressed: set[int],
    expected: FrameInput,
) -> None:
    key_state = defaultdict(bool, {symbol: True for symbol in pressed})
    assert controls_for_key_state(key_state) == expected


def test_controls_include_edge_triggered_start_request() -> None:
    key_state = defaultdict(bool)

    controls = controls_for_key_state(key_state, start_requested=True)

    assert controls == FrameInput(start_requested=True)
