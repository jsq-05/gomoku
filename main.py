"""五子棋程序入口。

用法：
    python main.py              # 默认人机对战（你执黑）
    python main.py --mode pvp   # 双人对战
    python main.py --mode pve   # 人机对战
"""

from __future__ import annotations

import argparse

from gomoku.ui import GomokuUI


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="五子棋小游戏")
    parser.add_argument(
        "--mode",
        choices=["pvp", "pve"],
        default="pve",
        help="pvp=双人对战，pve=人机对战（默认）",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    app = GomokuUI(mode=args.mode)
    app.run()


if __name__ == "__main__":
    main()
