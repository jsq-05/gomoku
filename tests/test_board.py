"""棋盘逻辑与 AI 的单元测试。

运行方式（在项目根目录）：
    python -m unittest discover -s tests -v
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gomoku.ai import choose_move
from gomoku.board import BLACK, WHITE, GomokuBoard


def play_moves(board, moves):
    """按 [(row, col), ...] 顺序落子（自动黑白交替）。"""
    for row, col in moves:
        assert board.place(row, col), f"落子失败: {(row, col)}"


class TestBoard(unittest.TestCase):
    def test_turn_switches_after_place(self):
        board = GomokuBoard()
        self.assertEqual(board.current, BLACK)
        self.assertTrue(board.place(7, 7))
        self.assertEqual(board.current, WHITE)
        self.assertEqual(board.grid[7][7], BLACK)

    def test_cannot_place_on_occupied(self):
        board = GomokuBoard()
        board.place(7, 7)
        self.assertFalse(board.place(7, 7))

    def test_horizontal_five_wins(self):
        board = GomokuBoard()
        # 黑在第 0 行连五，白在第 1 行格挡（不影响）
        moves = [
            (0, 0), (1, 0),
            (0, 1), (1, 1),
            (0, 2), (1, 2),
            (0, 3), (1, 3),
            (0, 4),
        ]
        play_moves(board, moves)
        self.assertEqual(board.winner, BLACK)
        self.assertTrue(board.is_over)
        self.assertEqual(len(board.win_line), 5)

    def test_diagonal_five_wins(self):
        board = GomokuBoard()
        moves = [
            (0, 0), (0, 1),
            (1, 1), (0, 2),
            (2, 2), (0, 3),
            (3, 3), (0, 4),
            (4, 4),
        ]
        play_moves(board, moves)
        self.assertEqual(board.winner, BLACK)

    def test_undo_restores_state(self):
        board = GomokuBoard()
        board.place(7, 7)
        board.place(8, 8)
        self.assertEqual(len(board.history), 2)
        self.assertTrue(board.undo())
        self.assertEqual(len(board.history), 1)
        self.assertEqual(board.current, WHITE)  # 撤销白棋，回合交还白
        self.assertEqual(board.grid[8][8], 0)
        self.assertEqual(board.grid[7][7], BLACK)

    def test_undo_clears_win(self):
        board = GomokuBoard()
        play_moves(board, [
            (0, 0), (1, 0),
            (0, 1), (1, 1),
            (0, 2), (1, 2),
            (0, 3), (1, 3),
            (0, 4),
        ])
        self.assertEqual(board.winner, BLACK)
        board.undo()
        self.assertIsNone(board.winner)
        self.assertEqual(board.current, BLACK)

    def test_draw_when_board_full(self):
        board = GomokuBoard(size=3)
        for r in range(3):
            for c in range(3):
                board.place(r, c)
        self.assertTrue(board.is_over)
        self.assertIsNone(board.winner)

    def test_coordinate_notation(self):
        board = GomokuBoard()
        board.place(0, 7)  # H1
        board.place(7, 0)  # A8
        self.assertEqual(board.history[0].coordinate(), "H1")
        self.assertEqual(board.history[1].coordinate(), "A8")
        self.assertIn("1. 黑 H1", board.export_record())


class TestAI(unittest.TestCase):
    def test_ai_blocks_opponent_four(self):
        """对手（黑）有冲四：左端被白堵，右端唯一空位必须封堵。"""
        board = GomokuBoard()
        # 白堵左端 (7,2)，黑在 3-6 连四
        board.grid[7][2] = WHITE
        for c in range(3, 7):
            board.grid[7][c] = BLACK
        move = choose_move(board, ai_player=WHITE)
        self.assertEqual(move, (7, 7))

    def test_ai_takes_winning_five(self):
        """AI（白）自己已有活四，应直接成五。"""
        board = GomokuBoard()
        for c in range(3, 7):
            board.grid[7][c] = WHITE
        move = choose_move(board, ai_player=WHITE)
        self.assertIn(move, [(7, 2), (7, 7)])

    def test_ai_returns_valid_empty_move(self):
        board = GomokuBoard()
        board.place(7, 7)
        move = choose_move(board, ai_player=WHITE)
        self.assertIsNotNone(move)
        self.assertTrue(board.is_empty(*move))


if __name__ == "__main__":
    unittest.main(verbosity=2)
