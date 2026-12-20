"""五子棋棋盘核心逻辑（纯 Python，不依赖任何图形库）。

棋盘为 15 x 15 的二维列表：
    0 = 空
    1 = 黑子
    2 = 白子

落子、胜负判定、悔棋、棋谱导出等全部在这里完成，便于单元测试。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

BOARD_SIZE = 15
EMPTY = 0
BLACK = 1
WHITE = 2

# 四个判定方向：横、竖、主对角线、副对角线
DIRECTIONS: Tuple[Tuple[int, int], ...] = (
    (0, 1),
    (1, 0),
    (1, 1),
    (1, -1),
)


@dataclass
class Move:
    """一步棋的记录。"""

    row: int
    col: int
    player: int

    def coordinate(self) -> str:
        """转换为棋谱坐标，例如第 0 行第 7 列 -> H1。

        列用字母 A-O，行用数字 1-15（从上到下）。
        """
        return f"{chr(ord('A') + self.col)}{self.row + 1}"


class GomokuBoard:
    """15x15 五子棋棋盘。"""

    def __init__(self, size: int = BOARD_SIZE) -> None:
        self.size = size
        self.grid: List[List[int]] = [
            [EMPTY for _ in range(size)] for _ in range(size)
        ]
        self.history: List[Move] = []
        self.current: int = BLACK
        self.winner: Optional[int] = None
        self.win_line: List[Tuple[int, int]] = []

    # ---------- 基础查询 ----------
    def in_bounds(self, row: int, col: int) -> bool:
        return 0 <= row < self.size and 0 <= col < self.size

    def is_empty(self, row: int, col: int) -> bool:
        return self.in_bounds(row, col) and self.grid[row][col] == EMPTY

    @property
    def is_over(self) -> bool:
        """游戏是否结束（有人获胜，或棋盘下满）。"""
        return self.winner is not None or len(self.history) >= self.size ** 2

    @property
    def move_count(self) -> int:
        return len(self.history)

    # ---------- 落子 ----------
    def place(self, row: int, col: int) -> bool:
        """在 (row, col) 落子。

        成功返回 True；若游戏已结束、坐标越界或位置已有棋子则返回 False。
        落子成功后自动切换回合，并在连五时记录胜者与获胜连线。
        """
        if self.is_over or not self.is_empty(row, col):
            return False

        player = self.current
        self.grid[row][col] = player
        self.history.append(Move(row, col, player))

        line = self._find_win_line(row, col, player)
        if line:
            self.winner = player
            self.win_line = line
        else:
            self.current = WHITE if player == BLACK else BLACK
        return True

    def _find_win_line(
        self, row: int, col: int, player: int
    ) -> List[Tuple[int, int]]:
        """检查最后落子点所在的四条线，返回连成 >=5 子的棋子坐标。"""
        for dr, dc in DIRECTIONS:
            cells = [(row, col)]
            for sign in (1, -1):
                nr, nc = row + dr * sign, col + dc * sign
                while (
                    self.in_bounds(nr, nc)
                    and self.grid[nr][nc] == player
                ):
                    cells.append((nr, nc))
                    nr += dr * sign
                    nc += dc * sign
            if len(cells) >= 5:
                cells.sort()
                return cells
        return []

    # ---------- 悔棋 / 重开 ----------
    def undo(self) -> bool:
        """撤销最近一步，返回是否成功。

        撤销后：清除胜负状态、把回合交还给被撤销的一方。
        """
        if not self.history:
            return False

        move = self.history.pop()
        self.grid[move.row][move.col] = EMPTY
        self.winner = None
        self.win_line = []
        self.current = move.player
        return True

    def reset(self) -> None:
        """清空棋盘，回到黑棋先手。"""
        self.grid = [
            [EMPTY for _ in range(self.size)] for _ in range(self.size)
        ]
        self.history.clear()
        self.current = BLACK
        self.winner = None
        self.win_line = []

    # ---------- 棋谱 ----------
    def notation(self) -> List[str]:
        """返回可读的棋谱列表，例如 ['1. 黑 H8', '2. 白 H9', ...]。"""
        lines: List[str] = []
        for index, move in enumerate(self.history, start=1):
            color = "黑" if move.player == BLACK else "白"
            lines.append(f"{index}. {color} {move.coordinate()}")
        return lines

    def export_record(self) -> str:
        """生成完整棋谱文本（含结果），用于导出文件。"""
        lines = self.notation()
        if self.winner is not None:
            result = f"结果：{'黑棋' if self.winner == BLACK else '白棋'}获胜"
        elif len(self.history) >= self.size ** 2:
            result = "结果：棋盘下满，平局"
        else:
            result = "结果：对局进行中"
        return "五子棋棋谱\n" + "\n".join(lines) + "\n" + result + "\n"
