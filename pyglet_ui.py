from dataclasses import dataclass
from typing import Protocol

import pyglet
from pyglet import shapes
from pyglet.window import Window, key

from debug_writer import DebugWriter
from game import (
    Arena,
    FrameInput,
    GamePhase,
    GameRules,
    GameState,
    Paddle,
    new_game,
    step_game,
)


TARGET_FPS = 60
MAX_DELTA_TIME = 1 / 30
PADDLE_WIDTH = 1.0
BALL_RADIUS = 0.75


@dataclass(frozen=True)
class Projection:
    scale: float
    horizontal_offset: float
    vertical_offset: float
    arena_height: float

    @classmethod
    def for_viewport(
        cls,
        arena: Arena,
        width: int,
        height: int,
    ) -> "Projection":
        scale = min(width / arena.width, height / arena.height)
        return cls(
            scale=scale,
            horizontal_offset=(width - arena.width * scale) / 2,
            vertical_offset=(height - arena.height * scale) / 2,
            arena_height=arena.height,
        )

    def point(self, horizontal: float, vertical: float) -> tuple[float, float]:
        return (
            self.horizontal_offset + horizontal * self.scale,
            self.vertical_offset + (self.arena_height - vertical) * self.scale,
        )


class KeyState(Protocol):
    def __getitem__(self, symbol: int, /) -> bool: ...


def controls_for_key_state(
    key_state: KeyState,
    start_requested: bool = False,
) -> FrameInput:
    return FrameInput(
        left_movement=float(key_state[key.S]) - float(key_state[key.A]),
        right_movement=float(key_state[key.L]) - float(key_state[key.K]),
        start_requested=start_requested,
    )


class PygletController:
    def __init__(self, window: Window) -> None:
        self.key_state = key.KeyStateHandler()
        self.start_requested = False
        window.push_handlers(self.key_state)
        window.push_handlers(self)

    def on_key_press(self, symbol: int, modifiers: int) -> None:
        if symbol == key.SPACE:
            self.start_requested = True

    def poll(self) -> FrameInput:
        controls = controls_for_key_state(
            self.key_state,
            start_requested=self.start_requested,
        )
        self.start_requested = False
        return controls


class PygletRenderer:
    def __init__(self) -> None:
        self.batch = pyglet.graphics.Batch()
        self.left_paddle = shapes.Rectangle(
            0,
            0,
            1,
            1,
            color=(255, 70, 70),
            batch=self.batch,
        )
        self.right_paddle = shapes.Rectangle(
            0,
            0,
            1,
            1,
            color=(90, 120, 255),
            batch=self.batch,
        )
        self.ball = shapes.Circle(
            0,
            0,
            1,
            color=(80, 255, 180),
            batch=self.batch,
        )
        self.score_label = pyglet.text.Label(
            "",
            font_size=24,
            color=(230, 230, 230, 255),
            anchor_x="center",
            anchor_y="top",
        )
        self.message_label = pyglet.text.Label(
            "",
            font_size=20,
            color=(230, 230, 230, 255),
            anchor_x="center",
            anchor_y="center",
        )

    def draw(
        self,
        game_state: GameState,
        arena: Arena,
        width: int,
        height: int,
    ) -> None:
        projection = Projection.for_viewport(arena, width, height)
        self._place_paddle(
            self.left_paddle,
            game_state.left_paddle,
            projection,
        )
        self._place_paddle(
            self.right_paddle,
            game_state.right_paddle,
            projection,
        )

        self.ball.position = projection.point(
            game_state.ball.horizontal,
            game_state.ball.vertical,
        )
        self.ball.radius = max(2.0, BALL_RADIUS * projection.scale)
        self.batch.draw()

        self.score_label.text = f"{game_state.score.left}     {game_state.score.right}"
        self.score_label.x = width / 2
        self.score_label.y = height - 20
        self.score_label.draw()

        if game_state.phase is GamePhase.SERVING:
            self.message_label.text = "Press SPACE to serve"
        elif game_state.phase is GamePhase.GAME_OVER:
            winner = game_state.winner.value.title() if game_state.winner else "Nobody"
            self.message_label.text = f"{winner} wins - press SPACE to restart"
        else:
            self.message_label.text = ""
        self.message_label.x = width / 2
        self.message_label.y = height / 2 + 60
        self.message_label.draw()

    @staticmethod
    def _place_paddle(
        rectangle: shapes.Rectangle,
        paddle: Paddle,
        projection: Projection,
    ) -> None:
        paddle_width = max(2.0, PADDLE_WIDTH * projection.scale)
        horizontal, bottom = projection.point(
            paddle.horizontal,
            paddle.bottom,
        )
        rectangle.position = horizontal - paddle_width / 2, bottom
        rectangle.width = paddle_width
        rectangle.height = 2 * paddle.radius * projection.scale


class PygletGameWindow(Window):
    def __init__(
        self,
        arena: Arena,
        rules: GameRules,
        debug_writer: DebugWriter | None = None,
    ) -> None:
        super().__init__(
            width=1000,
            height=600,
            caption="Airplane Pong",
            resizable=True,
            vsync=True,
        )
        self.arena = arena
        self.rules = rules
        self.debug_writer = debug_writer
        self.game_state = new_game(arena, rules)
        self.controller = PygletController(self)
        self.renderer = PygletRenderer()
        pyglet.clock.schedule_interval(self.update, 1 / TARGET_FPS)

    def update(self, delta_time: float) -> None:
        step_game(
            self.game_state,
            self.arena,
            self.controller.poll(),
            min(delta_time, MAX_DELTA_TIME),
            self.rules,
        )
        if self.debug_writer is not None:
            self.debug_writer.write(self.game_state, self.arena, self.rules)

    def on_draw(self) -> None:
        self.clear()
        self.renderer.draw(
            self.game_state,
            self.arena,
            self.width,
            self.height,
        )

    def on_close(self) -> None:
        pyglet.clock.unschedule(self.update)
        super().on_close()
