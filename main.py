#!/usr/bin/env python3
import math
import os
import sys
import termios
import time
from dataclasses import dataclass
import tty
import keyboard
import terminal_utils

BALL_SPEED = 100
DELTA_TIME = 1 / 120


@dataclass
class Receptor:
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
    left_receptor: Receptor
    right_receptor: Receptor
    ball: Ball
    score: Score
    point_scored: bool


def draw_game(pixels: list[list[str]]) -> None:
    for line in pixels:
        terminal_utils.print_rainbow("".join(line))


def left_player_scored(game_state: GameState, term_size: os.terminal_size) -> bool:
    return game_state.ball.horizontal == term_size.columns - 1


def right_player_scored(game_state: GameState, term_size: os.terminal_size) -> bool:
    return game_state.ball.horizontal == 1


def right_receptor_hit(
    game_state: GameState,
    term_size: os.terminal_size,
    right_receptor_vertical_offsets: range,
) -> bool:
    return (
        game_state.ball.horizontal >= term_size.columns - 2
        and game_state.ball.vertical in right_receptor_vertical_offsets
    )


def left_receptor_hit(
    game_state: GameState,
    term_size: os.terminal_size,
    left_receptor_vertical_offsets: range,
) -> bool:
    return (
        game_state.ball.horizontal <= 2
        and game_state.ball.vertical in left_receptor_vertical_offsets
    )


def bottom_hit(game_state: GameState, term_size: os.terminal_size) -> bool:
    return game_state.ball.horizontal == term_size.lines


def top_hit(game_state: GameState, term_size: os.terminal_size) -> bool:
    return game_state.ball.horizontal == 0


def run_game_frame(game_state: GameState, term_size: os.terminal_size) -> None:
    assert term_size.columns > 5
    assert term_size.lines > 5

    pixels = [[" " for _ in range(term_size.columns)] for _ in range(term_size.lines)]

    left_receptor_vertical_offsets = range(
        game_state.left_receptor.vertical - game_state.left_receptor.height // 2,
        game_state.left_receptor.vertical + game_state.left_receptor.height // 2 + 1,
    )
    right_receptor_vertical_offsets = range(
        game_state.right_receptor.vertical - game_state.left_receptor.height // 2,
        game_state.right_receptor.vertical + game_state.left_receptor.height // 2 + 1,
    )

    # receptors go 2 chars from edges
    # receptors must be at least 1 char wide
    # - (although the game will be stupid @ these dims)

    ## handle player controls

    pressed_key = keyboard.is_key_pressed()  # TODO get_pressed_keys()?

    # left receptor
    if pressed_key == "a":  # move left up
        game_state.left_receptor.vertical -= 1
    elif pressed_key == "s":  # move left down
        game_state.left_receptor.vertical += 1

    # right receptor
    if pressed_key == "k":  # move right up
        game_state.right_receptor.vertical -= 1
    elif pressed_key == "l":  # move right down
        game_state.right_receptor.vertical += 1

    ## handle receptor hits

    # when a receptor is hit, calculate the angle the ball should travel
    if right_receptor_hit(game_state, term_size, right_receptor_vertical_offsets):
        # 270 + (13.5 * ball_offset_from_receptor_center)
        receptor_height = len(right_receptor_vertical_offsets)
        center = receptor_height // 2 + 1
        offset_from_center = (
            receptor_height
            - (right_receptor_vertical_offsets[-1] - game_state.ball.vertical)
        ) - center
        game_state.ball.angle = 270 - (13.5 * offset_from_center)
    elif left_receptor_hit(game_state, term_size, left_receptor_vertical_offsets):
        # 90 + (13.5 * ball_offset_from_receptor_center)
        receptor_height = len(left_receptor_vertical_offsets)
        center = receptor_height // 2 + 1
        offset_from_center = (
            receptor_height
            - (left_receptor_vertical_offsets[-1] - game_state.ball.vertical)
        ) - center
        game_state.ball.angle = 90 + (13.5 * offset_from_center)

    # TODO: handle reflection when hitting top or bottom of terminal
    if bottom_hit(game_state, term_size):
        ...
    elif top_hit(game_state, term_size):
        ...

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

    ## draw updates to the terminal screen

    # left receptor
    for vertical_offset in left_receptor_vertical_offsets:
        pixels[vertical_offset][2] = "="

    # right receptor
    for vertical_offset in right_receptor_vertical_offsets:
        pixels[vertical_offset][term_size.columns - 2] = "="

    # ball
    ball_x = int(game_state.ball.vertical)
    ball_y = int(game_state.ball.horizontal)
    pixels[ball_x][ball_y] = "*"

    draw_game(pixels)


def get_new_receptor(term_size: os.terminal_size) -> Receptor:
    return Receptor(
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
        left_receptor=get_new_receptor(term_size),
        right_receptor=get_new_receptor(term_size),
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
        while game_state.running:
            new_term_size = os.get_terminal_size()
            if new_term_size != prev_term_size:
                # TODO idk why this doesnt trigger
                print("Handling resize")
                game_state = get_new_game_state(new_term_size)

            run_game_frame(game_state, new_term_size)
            if game_state.point_scored:
                game_state = get_new_game_state(
                    term_size=new_term_size,
                    prev_game_state=game_state,
                    reset_score=False,
                )

            time.sleep(DELTA_TIME)
            os.system("clear")
    finally:
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_term_state)

    return 0


if __name__ == "__main__":
    exit(main())
