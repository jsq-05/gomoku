"""五子棋贪心 AI。

思路：对每个候选空位，分别估算
  1. 自己落子后形成的进攻分（连五、活四、冲四、活三……）；
  2. 对手落子后形成的威胁分。
综合得分 = 进攻分 + 防守分 * 防守权重，选择最高分位置。

这是一个无需训练、可解释的启发式算法，适合课程项目演示；
它能赢下直接成五的机会、封堵对手的活四/冲四与活三，但不具备
深度搜索能力，属于“入门级 AI”。
"""

from __future__ import annotations

import random
from typing import List, Optional, Tuple

from .board import (
    BLACK,
    DIRECTIONS,
    EMPTY,
    WHITE,
    GomokuBoard,
)

# 不同棋型的分值。数值越大越优先。
SCORE_FIVE = 1_000_000
SCORE_OPEN_FOUR = 100_000
SCORE_FOUR = 10_000
SCORE_OPEN_THREE = 8_000
SCORE_THREE = 800
SCORE_OPEN_TWO = 500
SCORE_TWO = 80
SCORE_ONE = 20

DEFENSE_WEIGHT = 0.9
SEARCH_RADIUS = 2


def _line_score(
    grid: List[List[int]],
    row: int,
    col: int,
    dr: int,
    dc: int,
    player: int,
) -> int:
    """假设 player 在 (row, col) 落子，计算该方向上的棋型得分。

    沿方向正反两侧统计连续同色棋子数，以及两端是否被堵。
    """
    count = 1
    blocks = 0

    # 正方向
    nr, nc = row + dr, col + dc
    while 0 <= nr < len(grid) and 0 <= nc < len(grid[nr]) and grid[nr][nc] == player:
        count += 1
        nr += dr
        nc += dc
    if not (0 <= nr < len(grid) and 0 <= nc < len(grid[nr])) or grid[nr][nc] != EMPTY:
        blocks += 1

    # 反方向
    nr, nc = row - dr, col - dc
    while 0 <= nr < len(grid) and 0 <= nc < len(grid[nr]) and grid[nr][nc] == player:
        count += 1
        nr -= dr
        nc -= dc
    if not (0 <= nr < len(grid) and 0 <= nc < len(grid[nr])) or grid[nr][nc] != EMPTY:
        blocks += 1

    if count >= 5:
        return SCORE_FIVE
    if count == 4:
        if blocks == 0:
            return SCORE_OPEN_FOUR
        if blocks == 1:
            return SCORE_FOUR
        return 0
    if count == 3:
        if blocks == 0:
            return SCORE_OPEN_THREE
        if blocks == 1:
            return SCORE_THREE
        return 0
    if count == 2:
        if blocks == 0:
            return SCORE_OPEN_TWO
        if blocks == 1:
            return SCORE_TWO
        return 0
    if count == 1:
        return SCORE_ONE if blocks == 0 else 0
    return 0


def evaluate_point(
    grid: List[List[int]], row: int, col: int, player: int
) -> int:
    """评估 player 在 (row, col) 落子的总得分（四个方向之和）。"""
    total = 0
    for dr, dc in DIRECTIONS:
        total += _line_score(grid, row, col, dr, dc, player)
    return total


def candidate_moves(
    board: GomokuBoard, radius: int = SEARCH_RADIUS
) -> List[Tuple[int, int]]:
    """返回已有棋子附近 radius 范围内的空位作为候选点。

    若棋盘为空（开局），直接返回天元。
    """
    if not board.history:
        center = board.size // 2
        return [(center, center)]

    candidates = set()
    for move in board.history:
        for dr in range(-radius, radius + 1):
            for dc in range(-radius, radius + 1):
                nr, nc = move.row + dr, move.col + dc
                if board.is_empty(nr, nc):
                    candidates.add((nr, nc))
    return list(candidates)


def choose_move(
    board: GomokuBoard,
    ai_player: int = WHITE,
    rng: Optional[random.Random] = None,
) -> Optional[Tuple[int, int]]:
    """为 AI 选择最佳落子位置。

    先看自己能否直接获胜，再看对手是否有必杀/威胁，
    最后按综合评分挑选；同分时加入微小随机扰动。
    """
    rng = rng or random.Random()
    opponent = BLACK if ai_player == WHITE else WHITE

    best_score = -1
    best_moves: List[Tuple[int, int]] = []

    for row, col in candidate_moves(board):
        attack = evaluate_point(board.grid, row, col, ai_player)
        defense = evaluate_point(board.grid, row, col, opponent)
        # 进攻略优先；防守乘以权重。微小扰动避免每局完全相同。
        score = attack + defense * DEFENSE_WEIGHT + rng.random()
        if score > best_score + 1e-9:
            best_score = score
            best_moves = [(row, col)]
        elif abs(score - best_score) <= 1e-9:
            best_moves.append((row, col))

    if not best_moves:
        return None
    return rng.choice(best_moves)
