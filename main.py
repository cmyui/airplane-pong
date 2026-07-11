#!/usr/bin/env python3
import dataclasses
import json
import math
import os
import sys
import termios
import time
import tty
from dataclasses import dataclass

import keyboard_utils
import terminal_utils

BALL_SPEED = 100
TARGET_FPS = 60
DELTA_TIME = 1 / TARGET_FPS
DEBUG = True


@dataclass
class Paddle:
    vertical: int
    # horizontal fixed @ edges+-2
    height: int


@dataclass
class Ball:
    # NOTE: ball pos may technically be between pixels
    #       draw chooses closest pixel to draw it to
    vertical: float
    horizontal: float

    angle: float  # (0 is up, 180 is down)


@dataclass
class Score:
    left: int
    right: int


@dataclass
class GameState:
    running: bool
    left_paddle: Paddle
    right_paddle: Paddle
    ball: Ball
    score: Score
    point_scored: bool


def write_game_state_to_debug_file(
    game_state: GameState,
    term_size: os.terminal_size,
) -> None:
    file_data = {
        "game_state": dataclasses.asdict(game_state),
        "term_size": term_size,
    }
    with open("debug_file.json", "w+") as f:
        f.write(json.dumps(file_data, indent=2))


def render(
    game_state: GameState,
    term_size: os.terminal_size,
    left_paddle_vertical_offsets: range,
    right_paddle_vertical_offsets: range,
) -> None:
    pixels = [[" " for _ in range(term_size.columns)] for _ in range(term_size.lines)]

    # left paddle
    for vertical_offset in left_paddle_vertical_offsets:
        pixels[vertical_offset][2] = "="

    # right paddle
    for vertical_offset in right_paddle_vertical_offsets:
        pixels[vertical_offset][term_size.columns - 2] = "="

    # ball
    ball_x = int(game_state.ball.vertical)
    ball_y = int(game_state.ball.horizontal)
    pixels[ball_x][ball_y] = "*"

    # write resulting pixels to terminal
    frame = "\n".join(
        terminal_utils.ansi_rainbow_text("".join(line)) for line in pixels
    )
    sys.stdout.write(terminal_utils.CURSOR_HOME)
    sys.stdout.write(frame)
    sys.stdout.flush()


def left_player_scored(game_state: GameState, term_size: os.terminal_size) -> bool:
    return game_state.ball.horizontal >= term_size.columns - 1


def right_player_scored(game_state: GameState, term_size: os.terminal_size) -> bool:
    return game_state.ball.horizontal <= 1


def right_paddle_hit(
    game_state: GameState,
    term_size: os.terminal_size,
    right_paddle_vertical_offsets: range,
) -> bool:
    return (
        game_state.ball.horizontal >= term_size.columns - 2
        # TODO one of these should prob be < or > without =
        and game_state.ball.vertical >= right_paddle_vertical_offsets[0]
        and game_state.ball.vertical <= right_paddle_vertical_offsets[-1]
    )


def left_paddle_hit(
    game_state: GameState,
    term_size: os.terminal_size,
    left_paddle_vertical_offsets: range,
) -> bool:
    return (
        game_state.ball.horizontal <= 2
        # TODO one of these should prob be < or > without =
        and game_state.ball.vertical >= left_paddle_vertical_offsets[0]
        and game_state.ball.vertical <= left_paddle_vertical_offsets[-1]
    )


def bottom_hit(game_state: GameState, term_size: os.terminal_size) -> bool:
    return game_state.ball.vertical >= term_size.lines - 1


def top_hit(game_state: GameState, term_size: os.terminal_size) -> bool:
    return game_state.ball.vertical <= 1


def get_angle_change_for_paddle_hit(
    game_state: GameState,
    term_size: os.terminal_size,
    paddle: Paddle,
    paddle_vertical_offsets: range,
) -> float:
    half_span = (paddle.height - 1) / 2
    center = paddle.height // 2 + 1
    offset_from_center = (
        paddle.height - (paddle_vertical_offsets[-1] - game_state.ball.vertical)
    ) - center
    relative_hit = offset_from_center / half_span
    max_angle_change = 10.0  # TODO normalize by term height
    return max_angle_change * relative_hit


def run_game_frame(game_state: GameState, term_size: os.terminal_size) -> None:
    assert term_size.columns > 5
    assert term_size.lines > 5

    left_paddle_vertical_offsets = range(
        game_state.left_paddle.vertical - game_state.left_paddle.height // 2,
        game_state.left_paddle.vertical + game_state.left_paddle.height // 2 + 1,
    )
    right_paddle_vertical_offsets = range(
        game_state.right_paddle.vertical - game_state.left_paddle.height // 2,
        game_state.right_paddle.vertical + game_state.left_paddle.height // 2 + 1,
    )

    # paddles go 2 chars from edges
    # paddles must be at least 1 char wide
    # - (although the game will be stupid @ these dims)

    ## handle player controls
    # TODO: don't let players move paddles outside of term bounds

    pressed_key = keyboard_utils.is_key_pressed()  # TODO get_pressed_keys()?

    # left paddle
    if pressed_key == "a":  # move left up
        game_state.left_paddle.vertical -= 1
    elif pressed_key == "s":  # move left down
        game_state.left_paddle.vertical += 1

    # right paddle
    if pressed_key == "k":  # move right up
        game_state.right_paddle.vertical -= 1
    elif pressed_key == "l":  # move right down
        game_state.right_paddle.vertical += 1

    ## handle paddle hits

    # when a paddle is hit, calculate the angle the ball should travel
    if right_paddle_hit(game_state, term_size, right_paddle_vertical_offsets):
        new_angle = get_angle_change_for_paddle_hit(
            game_state,
            term_size,
            game_state.right_paddle,
            right_paddle_vertical_offsets,
        )
        game_state.ball.angle = 270 - new_angle
    elif left_paddle_hit(game_state, term_size, left_paddle_vertical_offsets):
        new_angle = get_angle_change_for_paddle_hit(
            game_state,
            term_size,
            game_state.left_paddle,
            left_paddle_vertical_offsets,
        )
        game_state.ball.angle = 90 + new_angle

    ball_angle_radians = math.radians(game_state.ball.angle)
    velocity_y = BALL_SPEED * math.sin(ball_angle_radians)
    velocity_x = -BALL_SPEED * math.cos(ball_angle_radians)

    game_state.ball.vertical += velocity_x * DELTA_TIME
    game_state.ball.horizontal += velocity_y * DELTA_TIME

    ## handle players scoring points

    if left_player_scored(game_state, term_size):
        game_state.score.left += 1
        game_state.point_scored = True
        return
    elif right_player_scored(game_state, term_size):
        game_state.score.right += 1
        game_state.point_scored = True
        return

    # TODO: handle reflection when hitting top or bottom of terminal
    if bottom_hit(game_state, term_size):
        if game_state.ball.angle < 180:
            diff_from_90 = abs(90 - game_state.ball.angle)
            game_state.ball.angle -= diff_from_90 * 2
        else:
            diff_from_270 = abs(270 - game_state.ball.angle)
            game_state.ball.angle += diff_from_270 * 2
    elif top_hit(game_state, term_size):
        if game_state.ball.angle < 180:
            diff_from_90 = abs(90 - game_state.ball.angle)
            game_state.ball.angle += diff_from_90 * 2
        else:
            diff_from_270 = abs(270 - game_state.ball.angle)
            game_state.ball.angle -= diff_from_270 * 2

    if DEBUG:
        write_game_state_to_debug_file(game_state, term_size)

    render(
        game_state,
        term_size,
        left_paddle_vertical_offsets,
        right_paddle_vertical_offsets,
    )


def get_new_paddle(term_size: os.terminal_size) -> Paddle:
    return Paddle(
        vertical=term_size.lines // 2,
        height=min(term_size.lines - 2, 5),
    )


def get_new_ball(term_size: os.terminal_size) -> Ball:
    return Ball(
        vertical=term_size.lines // 2,
        horizontal=term_size.columns // 2,
        angle=90.0,  # goes right first
    )


def get_new_game_state(
    term_size: os.terminal_size,
    prev_game_state: GameState | None = None,
    reset_score: bool = False,
) -> GameState:
    new_game_state = GameState(
        running=True,
        left_paddle=get_new_paddle(term_size),
        right_paddle=get_new_paddle(term_size),
        ball=get_new_ball(term_size),
        score=(
            Score(left=0, right=0)
            if not prev_game_state or reset_score
            else prev_game_state.score
        ),
        point_scored=False,
    )
    return new_game_state


def main() -> int:
    prev_term_size = os.get_terminal_size()
    game_state = get_new_game_state(prev_term_size)

    old_term_state = termios.tcgetattr(sys.stdin)

    try:
        tty.setcbreak(sys.stdin.fileno())
        sys.stdout.write(
            terminal_utils.CLEAR_SCREEN
            + terminal_utils.CURSOR_HOME
            + terminal_utils.HIDE_CURSOR
        )
        while game_state.running:
            try:
                frame_start = time.perf_counter()

                new_term_size = os.get_terminal_size()
                if new_term_size != prev_term_size:
                    print("Handling resize")
                    game_state = get_new_game_state(new_term_size)
                    sys.stdout.write(
                        terminal_utils.CLEAR_SCREEN + terminal_utils.CURSOR_HOME
                    )
                    prev_term_size = new_term_size

                run_game_frame(game_state, new_term_size)

                if game_state.point_scored:
                    game_state = get_new_game_state(
                        term_size=new_term_size,
                        prev_game_state=game_state,
                        reset_score=False,
                    )

                frame_end = time.perf_counter()
                elapsed = frame_end - frame_start
                remaining = DELTA_TIME - elapsed
                if remaining > 0:
                    time.sleep(remaining)

            except (KeyboardInterrupt, EOFError):
                game_state.running = False
    finally:
        sys.stdout.write(terminal_utils.SHOW_CURSOR + "\n")
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_term_state)

    return 0


if __name__ == "__main__":
    exit(main())
