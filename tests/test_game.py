import math

import pytest

from game import (
    Arena,
    FrameInput,
    GamePhase,
    GameRules,
    Player,
    Score,
    apply_controls,
    new_game,
    step_game,
)


@pytest.fixture
def arena() -> Arena:
    return Arena()


@pytest.fixture
def rules() -> GameRules:
    return GameRules()


def new_playing_game(arena: Arena, rules: GameRules):
    state = new_game(arena, rules)
    state.phase = GamePhase.PLAYING
    return state


def test_left_paddle_overshoot_bounces_without_scoring(
    arena: Arena,
    rules: GameRules,
) -> None:
    state = new_playing_game(arena, rules)
    state.ball.horizontal = state.left_paddle.horizontal + 1.5
    state.ball.vertical = state.left_paddle.vertical
    state.ball.horizontal_velocity = -rules.ball_speed

    event = step_game(state, arena, FrameInput(), 0.05, rules)

    assert event is None
    assert state.ball.horizontal == state.left_paddle.horizontal
    assert state.ball.horizontal_velocity > 0
    assert state.score == Score()


def test_right_paddle_overshoot_bounces_without_scoring(
    arena: Arena,
    rules: GameRules,
) -> None:
    state = new_playing_game(arena, rules)
    state.ball.horizontal = state.right_paddle.horizontal - 1.5
    state.ball.vertical = state.right_paddle.vertical
    state.ball.horizontal_velocity = rules.ball_speed

    event = step_game(state, arena, FrameInput(), 0.05, rules)

    assert event is None
    assert state.ball.horizontal == state.right_paddle.horizontal
    assert state.ball.horizontal_velocity < 0
    assert state.score == Score()


def test_missing_left_paddle_scores_for_right_player(
    arena: Arena,
    rules: GameRules,
) -> None:
    state = new_playing_game(arena, rules)
    state.ball.horizontal = state.left_paddle.horizontal + 1.5
    state.ball.vertical = state.left_paddle.top - 0.1
    state.ball.horizontal_velocity = -rules.ball_speed

    event = step_game(state, arena, FrameInput(), 0.05, rules)

    assert event is not None
    assert event.player is Player.RIGHT
    assert state.score == Score(left=0, right=1)
    assert state.phase is GamePhase.SERVING
    assert state.ball.horizontal == arena.width / 2
    assert state.ball.vertical == arena.height / 2


def test_missing_right_paddle_scores_for_left_player(
    arena: Arena,
    rules: GameRules,
) -> None:
    state = new_playing_game(arena, rules)
    state.ball.horizontal = state.right_paddle.horizontal - 1.5
    state.ball.vertical = state.right_paddle.bottom + 0.1
    state.ball.horizontal_velocity = rules.ball_speed

    event = step_game(state, arena, FrameInput(), 0.05, rules)

    assert event is not None
    assert event.player is Player.LEFT
    assert state.score == Score(left=1, right=0)
    assert state.phase is GamePhase.SERVING


def test_paddle_edge_controls_rebound_direction_and_preserves_speed(
    arena: Arena,
    rules: GameRules,
) -> None:
    state = new_playing_game(arena, rules)
    state.ball.horizontal = state.left_paddle.horizontal + 1.5
    state.ball.vertical = state.left_paddle.top
    state.ball.horizontal_velocity = -rules.ball_speed

    step_game(state, arena, FrameInput(), 0.05, rules)

    assert state.ball.vertical_velocity < 0
    assert math.hypot(
        state.ball.vertical_velocity,
        state.ball.horizontal_velocity,
    ) == pytest.approx(rules.ball_speed)


def test_wall_collision_reverses_vertical_velocity(
    arena: Arena,
    rules: GameRules,
) -> None:
    state = new_playing_game(arena, rules)
    state.ball.vertical = 0.1
    state.ball.vertical_velocity = -20.0

    event = step_game(state, arena, FrameInput(), 0.01, rules)

    assert event is None
    assert state.ball.vertical == 0
    assert state.ball.vertical_velocity == 20.0


def test_controls_are_clamped_to_the_arena(
    arena: Arena,
    rules: GameRules,
) -> None:
    state = new_game(arena, rules)

    apply_controls(
        state,
        arena,
        FrameInput(left_movement=-1.0, right_movement=1.0),
        delta_time=1.0,
        rules=rules,
    )

    assert state.left_paddle.vertical == state.left_paddle.radius
    assert state.right_paddle.vertical == arena.height - state.right_paddle.radius


def test_new_game_waits_for_space_before_serving(
    arena: Arena,
    rules: GameRules,
) -> None:
    state = new_game(arena, rules)
    initial_horizontal = state.ball.horizontal

    step_game(state, arena, FrameInput(), 1 / 60, rules)

    assert state.phase is GamePhase.SERVING
    assert state.ball.horizontal == initial_horizontal

    step_game(
        state,
        arena,
        FrameInput(start_requested=True),
        1 / 60,
        rules,
    )

    assert state.phase is GamePhase.PLAYING
    assert state.ball.horizontal == initial_horizontal


def test_winning_point_ends_match(
    arena: Arena,
    rules: GameRules,
) -> None:
    state = new_playing_game(arena, rules)
    state.score.left = rules.winning_score - 1
    state.ball.horizontal = state.right_paddle.horizontal - 1.5
    state.ball.vertical = state.right_paddle.bottom + 0.1
    state.ball.horizontal_velocity = rules.ball_speed

    event = step_game(state, arena, FrameInput(), 0.05, rules)

    assert event is not None
    assert event.player is Player.LEFT
    assert state.score.left == rules.winning_score
    assert state.phase is GamePhase.GAME_OVER
    assert state.winner is Player.LEFT


def test_space_restarts_completed_match(
    arena: Arena,
    rules: GameRules,
) -> None:
    state = new_game(arena, rules)
    state.score = Score(left=rules.winning_score, right=4)
    state.phase = GamePhase.GAME_OVER
    state.winner = Player.LEFT

    step_game(
        state,
        arena,
        FrameInput(start_requested=True),
        1 / 60,
        rules,
    )

    assert state.score == Score()
    assert state.phase is GamePhase.PLAYING
    assert state.winner is None
    assert state.ball.horizontal == arena.width / 2
    assert state.ball.vertical == arena.height / 2
