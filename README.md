# Pong (made mostly on an airplane)

Boredom while flying to Italy. Guy beside me told me he wrote Pong in high
school; inspiration acquired.

## Run

```sh
uv run main.py
```

The left paddle uses `A`/`S`; the right paddle uses `K`/`L`. Press `Ctrl-C` or
`Ctrl-D` to quit.

## Architecture

- `game.py` contains UI-independent game state and deterministic physics.
- `terminal_ui.py` adapts terminal input and ANSI rendering to the game types.
- `main.py` composes controllers, renderers, debugging, and frame timing.

The game uses a fixed logical arena, so changing display size or renderer does
not change its physics. Controllers translate device input into `FrameInput`;
renderers consume `GameState` and map logical coordinates to their display.

## Test

```sh
uv run pytest
```
