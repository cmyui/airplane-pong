import select
import sys


def is_key_pressed() -> str | None:
    has_pressed = select.select([sys.stdin], [], [], 0) == ([sys.stdin], [], [])
    if has_pressed:
        return sys.stdin.read(1).lower()
