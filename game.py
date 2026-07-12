import math
from dataclasses import dataclass
from enum import StrEnum


@dataclass(frozen=True)
class Arena:
    width: float = 100.0
    height: float = 60.0


@dataclass(frozen=True)
class GameRules:
    ball_speed: float = 100.0
    paddle_speed: float = 120.0
    paddle_radius: float = 5.0
    paddle_inset: float = 2.5
    max_bounce_angle: float = 10.0
    winning_score: int = 7


@dataclass(frozen=True)
class FrameInput:
    left_movement: float = 0.0
    right_movement: float = 0.0
    start_requested: bool = False


@dataclass
class Paddle:
    vertical: float
    horizontal: float
    radius: float

    @property
    def top(self) -> float:
        return self.vertical - self.radius

    @property
    def bottom(self) -> float:
        return self.vertical + self.radius

    def contains(self, vertical: float) -> bool:
        return self.top <= vertical <= self.bottom


@dataclass
class Ball:
    vertical: float
    horizontal: float
    vertical_velocity: float
    horizontal_velocity: float


@dataclass
class Score:
    left: int = 0
    right: int = 0


class Player(StrEnum):
    LEFT = "left"
    RIGHT = "right"


class GamePhase(StrEnum):
    SERVING = "serving"
    PLAYING = "playing"
    GAME_OVER = "game_over"


@dataclass
class GameState:
    left_paddle: Paddle
    right_paddle: Paddle
    ball: Ball
    score: Score
    phase: GamePhase
    winner: Player | None


@dataclass(frozen=True)
class PointScored:
    player: Player


def new_game(
    arena: Arena,
    rules: GameRules,
    score: Score | None = None,
) -> GameState:
    left_paddle, right_paddle, ball = _new_round_objects(arena, rules)
    return GameState(
        left_paddle=left_paddle,
        right_paddle=right_paddle,
        ball=ball,
        score=Score(left=score.left, right=score.right) if score else Score(),
        phase=GamePhase.SERVING,
        winner=None,
    )


def apply_controls(
    game_state: GameState,
    arena: Arena,
    controls: FrameInput,
    delta_time: float,
    rules: GameRules,
) -> None:
    movements = (
        (game_state.left_paddle, controls.left_movement),
        (game_state.right_paddle, controls.right_movement),
    )
    for paddle, movement in movements:
        movement = max(-1.0, min(movement, 1.0))
        paddle.vertical += movement * rules.paddle_speed * delta_time
        paddle.vertical = max(
            paddle.radius,
            min(paddle.vertical, arena.height - paddle.radius),
        )


def step_game(
    game_state: GameState,
    arena: Arena,
    controls: FrameInput,
    delta_time: float,
    rules: GameRules,
) -> PointScored | None:
    if game_state.phase is GamePhase.SERVING:
        if controls.start_requested:
            game_state.phase = GamePhase.PLAYING
        return None

    if game_state.phase is GamePhase.GAME_OVER:
        if controls.start_requested:
            game_state.score = Score()
            game_state.winner = None
            game_state.phase = GamePhase.PLAYING
            _reset_positions(game_state, arena, rules)
        return None

    apply_controls(game_state, arena, controls, delta_time, rules)

    ball = game_state.ball
    previous_vertical = ball.vertical
    previous_horizontal = ball.horizontal

    ball.vertical += ball.vertical_velocity * delta_time
    ball.horizontal += ball.horizontal_velocity * delta_time

    _resolve_wall_collision(ball, arena)

    if ball.horizontal_velocity < 0:
        _resolve_paddle_collision(
            ball,
            game_state.left_paddle,
            previous_vertical,
            previous_horizontal,
            rebound_direction=1,
            rules=rules,
        )
    elif ball.horizontal_velocity > 0:
        _resolve_paddle_collision(
            ball,
            game_state.right_paddle,
            previous_vertical,
            previous_horizontal,
            rebound_direction=-1,
            rules=rules,
        )

    if ball.horizontal >= arena.width:
        game_state.score.left += 1
        event = PointScored(Player.LEFT)
    elif ball.horizontal <= 0:
        game_state.score.right += 1
        event = PointScored(Player.RIGHT)
    else:
        return None

    _reset_positions(game_state, arena, rules)
    player_score = (
        game_state.score.left if event.player is Player.LEFT else game_state.score.right
    )
    if player_score >= rules.winning_score:
        game_state.phase = GamePhase.GAME_OVER
        game_state.winner = event.player
    else:
        game_state.phase = GamePhase.SERVING
    return event


def _new_round_objects(
    arena: Arena,
    rules: GameRules,
) -> tuple[Paddle, Paddle, Ball]:
    center = arena.height / 2
    return (
        Paddle(
            vertical=center,
            horizontal=rules.paddle_inset,
            radius=rules.paddle_radius,
        ),
        Paddle(
            vertical=center,
            horizontal=arena.width - rules.paddle_inset,
            radius=rules.paddle_radius,
        ),
        Ball(
            vertical=center,
            horizontal=arena.width / 2,
            vertical_velocity=0.0,
            horizontal_velocity=rules.ball_speed,
        ),
    )


def _reset_positions(
    game_state: GameState,
    arena: Arena,
    rules: GameRules,
) -> None:
    (
        game_state.left_paddle,
        game_state.right_paddle,
        game_state.ball,
    ) = _new_round_objects(arena, rules)


def _resolve_wall_collision(ball: Ball, arena: Arena) -> None:
    if ball.vertical <= 0:
        ball.vertical = 0
        ball.vertical_velocity = abs(ball.vertical_velocity)
    elif ball.vertical >= arena.height:
        ball.vertical = arena.height
        ball.vertical_velocity = -abs(ball.vertical_velocity)


def _resolve_paddle_collision(
    ball: Ball,
    paddle: Paddle,
    previous_vertical: float,
    previous_horizontal: float,
    rebound_direction: int,
    rules: GameRules,
) -> bool:
    if rebound_direction > 0:
        crossed_paddle = previous_horizontal > paddle.horizontal >= ball.horizontal
    else:
        crossed_paddle = previous_horizontal < paddle.horizontal <= ball.horizontal

    horizontal_travel = ball.horizontal - previous_horizontal
    if not crossed_paddle or horizontal_travel == 0:
        return False

    crossing_fraction = (paddle.horizontal - previous_horizontal) / horizontal_travel
    hit_vertical = (
        previous_vertical + (ball.vertical - previous_vertical) * crossing_fraction
    )
    if not paddle.contains(hit_vertical):
        return False

    relative_hit = (hit_vertical - paddle.vertical) / paddle.radius
    max_vertical_speed = rules.ball_speed * math.sin(
        math.radians(rules.max_bounce_angle)
    )
    ball.vertical = hit_vertical
    ball.horizontal = paddle.horizontal
    ball.vertical_velocity = relative_hit * max_vertical_speed
    ball.horizontal_velocity = rebound_direction * math.sqrt(
        rules.ball_speed**2 - ball.vertical_velocity**2
    )
    return True
