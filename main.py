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
    radius: int

    @property
    def top(self) -> int:
        return self.vertical - self.radius

    @property
    def bottom(self) -> int:
        return self.vertical + self.radius

    def contains(self, vertical: float) -> bool:
        return self.top <= vertical <= self.bottom

    def rows(self) -> range:
        return range(self.top, self.bottom + 1)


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


def render(game_state: GameState, term_size: os.terminal_size) -> None:
    pixels = [[" "] * term_size.columns for _ in range(term_size.lines)]

    # left paddle
    for row in game_state.left_paddle.rows():
        pixels[row][2] = "="

    # right paddle
    for row in game_state.right_paddle.rows():
        pixels[row][term_size.columns - 2] = "="

    # ball
    ball_row = int(game_state.ball.vertical)
    ball_column = int(game_state.ball.horizontal)
    pixels[ball_row][ball_column] = "*"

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
    right_paddle: Paddle,
) -> bool:
    return (
        game_state.ball.horizontal >= term_size.columns - 2
        and right_paddle.contains(game_state.ball.vertical)
    )


def left_paddle_hit(
    game_state: GameState,
    term_size: os.terminal_size,
    left_paddle: Paddle,
) -> bool:
    return game_state.ball.horizontal <= 2 and left_paddle.contains(
        game_state.ball.vertical
    )


def bottom_hit(game_state: GameState, term_size: os.terminal_size) -> bool:
    return game_state.ball.vertical >= term_size.lines - 1


def top_hit(game_state: GameState, term_size: os.terminal_size) -> bool:
    return game_state.ball.vertical <= 1


def get_angle_change_for_paddle_hit(
    game_state: GameState,
    term_size: os.terminal_size,
    paddle: Paddle,
) -> float:
    offset = game_state.ball.vertical - paddle.vertical
    relative_hit = offset / paddle.radius
    max_angle_change = 10.0  # TODO normalize by term height
    return max_angle_change * relative_hit


def run_game_frame(game_state: GameState, term_size: os.terminal_size) -> None:
    assert term_size.columns > 5
    assert term_size.lines > 5

    # paddles go 2 chars from edges
    # paddles must be at least 1 char wide
    # - (although the game will be stupid @ these dims)

    ## handle player controls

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

    # don't let players move paddles outside of bounds
    for paddle in (game_state.left_paddle, game_state.right_paddle):
        paddle.vertical = min(
            max(paddle.vertical, paddle.radius + 1),
            term_size.lines - paddle.radius - 1,
        )

    ## handle ball movement

    ball_angle_radians = math.radians(game_state.ball.angle)
    horizontal_velocity = BALL_SPEED * math.sin(ball_angle_radians)
    vertical_velocity = -BALL_SPEED * math.cos(ball_angle_radians)

    game_state.ball.vertical += vertical_velocity * DELTA_TIME
    game_state.ball.horizontal += horizontal_velocity * DELTA_TIME

    # handle reflection when hitting top or bottom of playfield
    if bottom_hit(game_state, term_size) or top_hit(game_state, term_size):
        game_state.ball.angle = (180 - game_state.ball.angle) % 360
        game_state.ball.vertical = min(
            max(game_state.ball.vertical, 1),
            term_size.lines - 1,
        )

    ## handle paddle hits

    # when a paddle is hit, calculate the angle the ball should travel
    if right_paddle_hit(game_state, term_size, game_state.right_paddle):
        new_angle = get_angle_change_for_paddle_hit(
            game_state,
            term_size,
            game_state.right_paddle,
        )
        game_state.ball.angle = 270 - new_angle
        game_state.ball.horizontal = term_size.columns - 2
    elif left_paddle_hit(game_state, term_size, game_state.left_paddle):
        new_angle = get_angle_change_for_paddle_hit(
            game_state,
            term_size,
            game_state.left_paddle,
        )
        game_state.ball.angle = 90 + new_angle
        game_state.ball.horizontal = 2

    ## handle players scoring points

    if left_player_scored(game_state, term_size):
        game_state.score.left += 1
        game_state.point_scored = True
        return
    elif right_player_scored(game_state, term_size):
        game_state.score.right += 1
        game_state.point_scored = True
        return

    if DEBUG:
        write_game_state_to_debug_file(game_state, term_size)

    render(game_state, term_size)


def get_new_paddle(term_size: os.terminal_size) -> Paddle:
    return Paddle(
        vertical=term_size.lines // 2,
        radius=2,  # TODO: based on term_size.lines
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
) -> GameState:
    new_game_state = GameState(
        left_paddle=get_new_paddle(term_size),
        right_paddle=get_new_paddle(term_size),
        ball=get_new_ball(term_size),
        score=prev_game_state.score if prev_game_state else Score(left=0, right=0),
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
        while True:
            frame_start = time.perf_counter()

            new_term_size = os.get_terminal_size()
            if new_term_size != prev_term_size:
                print("Handling resize")
                game_state = get_new_game_state(
                    new_term_size,
                    prev_game_state=game_state,
                )
                sys.stdout.write(
                    terminal_utils.CLEAR_SCREEN + terminal_utils.CURSOR_HOME
                )
                prev_term_size = new_term_size

            run_game_frame(game_state, new_term_size)

            if game_state.point_scored:
                game_state = get_new_game_state(
                    term_size=new_term_size,
                    prev_game_state=game_state,
                )

            frame_end = time.perf_counter()
            elapsed = frame_end - frame_start
            remaining = DELTA_TIME - elapsed
            if remaining > 0:
                time.sleep(remaining)

    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        sys.stdout.write(terminal_utils.SHOW_CURSOR + "\n")
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_term_state)

    return 0


if __name__ == "__main__":
    exit(main())
