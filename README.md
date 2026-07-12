# Pong (made mostly on an airplane)

Boredom while flying to Italy. Guy beside me told me he wrote Pong in high
school; inspiration acquired.

## Run in the terminal

```sh
uv run main.py
```

The left paddle uses `A`/`S`; the right paddle uses `K`/`L`. Press `Space` to
serve or restart a completed match. The first player to seven wins. Press
`Ctrl-C` or `Ctrl-D` to quit.

## Run with OpenGL

```sh
uv run --extra opengl opengl_main.py
```

The OpenGL frontend uses the same controls and supports held or simultaneous
keys. Resize the window freely; the renderer preserves the arena's aspect ratio
with letterboxing.

## Architecture

- `game.py` contains UI-independent game state and deterministic physics.
- `terminal_ui.py` adapts terminal input and ANSI rendering to the game types.
- `pyglet_ui.py` provides a higher-resolution OpenGL window and controller.
- `main.py` and `opengl_main.py` are composition roots for their respective UIs.

The game uses a fixed logical arena, so changing display size or renderer does
not change its physics. Controllers translate device input into `FrameInput`;
renderers consume `GameState` and map logical coordinates to their display.

## Test

```sh
uv run pytest
```

Run the optional OpenGL adapter tests with `uv run --extra opengl pytest`.
