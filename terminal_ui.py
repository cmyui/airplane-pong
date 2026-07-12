import colorsys
import os
import select
import sys
import termios
import tty
from contextlib import contextmanager
from dataclasses import dataclass
from functools import cache
from typing import Iterator, TextIO

from game import Arena, FrameInput, GamePhase, GameState


CLEAR_SCREEN = "\x1b[2J"
CURSOR_HOME = "\x1b[H"
HIDE_CURSOR = "\x1b[?25l"
SHOW_CURSOR = "\x1b[?25h"
RESET_COLOR = "\x1b[0m"


@dataclass(frozen=True)
class Viewport:
    columns: int
    rows: int


def controls_for_key(key: str | None) -> FrameInput:
    match key:
        case "a":
            return FrameInput(left_movement=-1.0)
        case "s":
            return FrameInput(left_movement=1.0)
        case "k":
            return FrameInput(right_movement=-1.0)
        case "l":
            return FrameInput(right_movement=1.0)
        case " ":
            return FrameInput(start_requested=True)
        case _:
            return FrameInput()


class TerminalController:
    def __init__(self, stream: TextIO | None = None) -> None:
        self.stream = stream if stream is not None else sys.stdin

    def poll(self) -> FrameInput:
        ready = select.select([self.stream], [], [], 0)[0]
        if not ready:
            return FrameInput()

        key = self.stream.read(1)
        if not key:
            raise EOFError
        return controls_for_key(key.lower())


class TerminalRenderer:
    def __init__(self, stream: TextIO | None = None) -> None:
        self.stream = stream if stream is not None else sys.stdout
        self.previous_viewport: Viewport | None = None

    def render(self, game_state: GameState, arena: Arena) -> None:
        terminal_size = os.get_terminal_size(self.stream.fileno())
        viewport = Viewport(
            columns=terminal_size.columns,
            rows=terminal_size.lines,
        )
        if viewport != self.previous_viewport:
            self.stream.write(CLEAR_SCREEN)
            self.previous_viewport = viewport

        self.stream.write(CURSOR_HOME)
        self.stream.write(render_frame(game_state, arena, viewport))
        self.stream.flush()


def render_frame(
    game_state: GameState,
    arena: Arena,
    viewport: Viewport,
) -> str:
    return "\n".join(
        ansi_rainbow_text(row) for row in render_pixels(game_state, arena, viewport)
    )


def render_pixels(
    game_state: GameState,
    arena: Arena,
    viewport: Viewport,
) -> list[str]:
    if viewport.columns <= 5 or viewport.rows <= 5:
        raise ValueError("viewport must be at least 6 columns by 6 rows")

    pixels = [[" "] * viewport.columns for _ in range(viewport.rows)]

    for paddle in (game_state.left_paddle, game_state.right_paddle):
        column = _logical_to_index(
            paddle.horizontal,
            arena.width,
            viewport.columns,
        )
        top = _logical_to_index(paddle.top, arena.height, viewport.rows)
        bottom = _logical_to_index(paddle.bottom, arena.height, viewport.rows)
        for row in range(top, bottom + 1):
            pixels[row][column] = "="

    ball_row = _logical_to_index(
        game_state.ball.vertical,
        arena.height,
        viewport.rows,
    )
    ball_column = _logical_to_index(
        game_state.ball.horizontal,
        arena.width,
        viewport.columns,
    )
    pixels[ball_row][ball_column] = "*"

    _draw_centered_text(
        pixels,
        row=0,
        text=f"{game_state.score.left} : {game_state.score.right}",
    )
    if game_state.phase is GamePhase.SERVING:
        _draw_centered_text(pixels, row=2, text="Press SPACE to serve")
    elif game_state.phase is GamePhase.GAME_OVER:
        winner = game_state.winner.value.title() if game_state.winner else "Nobody"
        _draw_centered_text(
            pixels,
            row=2,
            text=f"{winner} wins - press SPACE to restart",
        )
    return ["".join(row) for row in pixels]


def _draw_centered_text(
    pixels: list[list[str]],
    row: int,
    text: str,
) -> None:
    visible_text = text[: len(pixels[row])]
    start = (len(pixels[row]) - len(visible_text)) // 2
    pixels[row][start : start + len(visible_text)] = visible_text


def _logical_to_index(value: float, maximum: float, size: int) -> int:
    value = max(0.0, min(value, maximum))
    return round(value / maximum * (size - 1))


@cache
def _rainbow_prefixes(
    length: int,
    end: float = 2 / 3,
) -> tuple[str, ...]:
    divisor = max(length - 1, 1)
    colors = (
        colorsys.hls_to_rgb(end * index / divisor, 0.5, 1) for index in range(length)
    )
    return tuple(
        f"\x1b[38;2;{int(red * 255)};{int(green * 255)};{int(blue * 255)}m"
        for red, green, blue in colors
    )


def ansi_rainbow_text(message: str, end: float = 2 / 3) -> str:
    prefixes = _rainbow_prefixes(len(message), end=end)
    return (
        "".join(
            f"{prefix}{character}"
            for prefix, character in zip(prefixes, message, strict=True)
        )
        + RESET_COLOR
    )


@contextmanager
def terminal_session(
    input_stream: TextIO | None = None,
    output_stream: TextIO | None = None,
) -> Iterator[None]:
    resolved_input: TextIO = sys.stdin if input_stream is None else input_stream
    resolved_output: TextIO = sys.stdout if output_stream is None else output_stream
    old_terminal_state = termios.tcgetattr(resolved_input)

    try:
        tty.setcbreak(resolved_input.fileno())
        resolved_output.write(CLEAR_SCREEN + CURSOR_HOME + HIDE_CURSOR)
        resolved_output.flush()
        yield
    finally:
        resolved_output.write(SHOW_CURSOR + "\n")
        resolved_output.flush()
        termios.tcsetattr(resolved_input, termios.TCSADRAIN, old_terminal_state)
