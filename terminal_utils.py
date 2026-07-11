import colorsys
from functools import cache


@cache
def rainbow_color_stops(
    n: int = 10, lum: float = 0.5, end: float = 2 / 3
) -> list[tuple[int, int, int]]:
    # https://stackoverflow.com/a/58811633
    return [
        (int(r * 255), int(g * 255), int(b * 255))
        for r, g, b in [
            colorsys.hls_to_rgb(end * i / (n - 1), lum, 1) for i in range(n)
        ]
    ]


def _fmt_rainbow(msg: str, end: float = 2 / 3) -> str:
    cols = [
        f"\x1b[38;2;{r};{g};{b}m"
        for r, g, b in rainbow_color_stops(n=len(msg), end=end)
    ]
    return "".join([f"{cols[i]}{c}" for i, c in enumerate(msg)]) + "\x1b[0m"


def print_rainbow(msg: str, rainbow_end: float = 2 / 3, end: str = "\n") -> None:
    print(f"{_fmt_rainbow(msg, rainbow_end)}{end}", end="")
