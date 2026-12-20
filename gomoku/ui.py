"""五子棋 Pygame 图形界面。

功能：
- 15x15 棋盘绘制、星位、坐标、最后一手标记、获胜连线高亮
- 双人对战 / 人机对战（玩家执黑，AI 执白）两种模式
- 黑白双方用时统计、步数显示
- 悔棋（人机模式自动回退一整轮）、重新开始、导出棋谱
- 键盘快捷键：R 重开、U 悔棋、E 导出棋谱
"""

from __future__ import annotations

import os
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional, Tuple

import pygame

from .ai import choose_move
from .board import BLACK, WHITE, EMPTY, GomokuBoard

# ---------- 窗口与布局 ----------
WIDTH, HEIGHT = 720, 860
TOP_H = 78
BOTTOM_H = 70
MARGIN = 42
CELL = 44
BOARD_PX = CELL * 14
X0 = (WIDTH - BOARD_PX) // 2
Y0 = TOP_H + 40  # 留出顶部信息栏，棋盘背景从 Y0-MARGIN 开始，避免遮挡文字

# ---------- 颜色 ----------
BG = (245, 235, 215)
BOARD_BG = (222, 184, 135)
LINE = (60, 40, 20)
STAR = (60, 40, 20)
BLACK_STONE = (25, 25, 25)
WHITE_STONE = (248, 248, 248)
WHITE_EDGE = (120, 120, 120)
LAST_MARK = (220, 60, 60)
WIN_LINE = (220, 50, 50)
PANEL = (255, 250, 240)
BTN_BG = (70, 110, 150)
BTN_HOVER = (90, 135, 180)
BTN_TEXT = (255, 255, 255)
TEXT_DARK = (45, 35, 25)
TEXT_GRAY = (110, 100, 90)
OVERLAY = (0, 0, 0, 150)

AI_THINK_DELAY = 0.45  # AI 思考延迟（秒），避免瞬间落子


def load_font(size: int, bold: bool = False) -> pygame.font.Font:
    """跨平台加载中文字体，找不到则退回 pygame 默认字体。"""
    candidates = [
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/simhei.ttf",
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Light.ttc",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                font = pygame.font.Font(path, size)
                font.set_bold(bold)
                return font
            except pygame.error:
                continue
    font = pygame.font.SysFont(None, size, bold=bold)
    return font


@dataclass
class Button:
    rect: pygame.Rect
    label: str
    action: str

    def draw(self, surface: pygame.Surface, font: pygame.font.Font, mouse: Tuple[int, int]) -> None:
        hover = self.rect.collidepoint(mouse)
        pygame.draw.rect(
            surface, BTN_HOVER if hover else BTN_BG, self.rect, border_radius=10
        )
        text = font.render(self.label, True, BTN_TEXT)
        surface.blit(
            text,
            (
                self.rect.centerx - text.get_width() // 2,
                self.rect.centery - text.get_height() // 2,
            ),
        )

    def clicked(self, pos: Tuple[int, int]) -> bool:
        return self.rect.collidepoint(pos)


class GomokuUI:
    def __init__(self, mode: str = "pve") -> None:
        pygame.init()
        pygame.display.set_caption("五子棋 Gomoku")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.font_title = load_font(26, bold=True)
        self.font_info = load_font(20, bold=True)
        self.font_small = load_font(16)
        self.font_btn = load_font(19, bold=True)
        self.font_over = load_font(40, bold=True)

        self.mode = mode  # "pvp" 双人 | "pve" 人机
        self.board = GomokuBoard()
        self.elapsed = {BLACK: 0.0, WHITE: 0.0}
        self.ai_thinking = False
        self.think_timer = 0.0
        self.status_msg = ""
        self.status_timer = 0.0

        self.buttons = self._build_buttons()
        self._set_status("人机模式：你执黑先行", 3.0)

    # ---------- 按钮 ----------
    def _build_buttons(self) -> List[Button]:
        labels = [
            ("悔棋 (U)", "undo"),
            ("重新开始 (R)", "reset"),
            ("导出棋谱 (E)", "export"),
            ("切换模式", "switch"),
        ]
        gap = 14
        total_w = WIDTH - 2 * MARGIN
        bw = (total_w - gap * (len(labels) - 1)) // len(labels)
        bh = 48
        y = HEIGHT - 60
        buttons: List[Button] = []
        for i, (label, action) in enumerate(labels):
            x = MARGIN + i * (bw + gap)
            buttons.append(Button(pygame.Rect(x, y, bw, bh), label, action))
        return buttons

    def _set_status(self, msg: str, duration: float = 2.5) -> None:
        self.status_msg = msg
        self.status_timer = duration

    # ---------- 坐标换算 ----------
    def _pixel_to_cell(self, x: int, y: int) -> Optional[Tuple[int, int]]:
        """把鼠标像素坐标吸附到最近的交叉点。"""
        col = round((x - X0) / CELL)
        row = round((y - Y0) / CELL)
        if not self.board.in_bounds(row, col):
            return None
        px = X0 + col * CELL
        py = Y0 + row * CELL
        if abs(x - px) > CELL * 0.5 or abs(y - py) > CELL * 0.5:
            return None
        return row, col

    # ---------- 游戏动作 ----------
    def _restart(self) -> None:
        self.board.reset()
        self.elapsed = {BLACK: 0.0, WHITE: 0.0}
        self.ai_thinking = False
        self.think_timer = 0.0
        self._set_status("新对局开始，黑棋先行", 2.0)

    def _switch_mode(self) -> None:
        self.mode = "pvp" if self.mode == "pve" else "pve"
        self._restart()
        if self.mode == "pve":
            self._set_status("已切换为人机模式：你执黑", 2.5)
        else:
            self._set_status("已切换为双人对战", 2.5)

    def _undo(self) -> None:
        if not self.board.history:
            self._set_status("没有可悔的棋", 1.5)
            return
        self.board.undo()
        # 人机模式：若撤销后轮到 AI（白），说明只撤掉了玩家的棋，再撤 AI 那步
        if self.mode == "pve" and self.board.current == WHITE and self.board.history:
            self.board.undo()
        self.ai_thinking = False
        self.think_timer = 0.0
        self._set_status("已悔棋", 1.5)

    def _export(self) -> None:
        if not self.board.history:
            self._set_status("暂无可导出的棋谱", 1.5)
            return
        filename = f"gomoku_record_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        try:
            with open(filename, "w", encoding="utf-8") as f:
                f.write(self.board.export_record())
            self._set_status(f"棋谱已导出：{filename}", 3.0)
        except OSError as exc:
            self._set_status(f"导出失败：{exc}", 3.0)

    def _try_player_move(self, pos: Tuple[int, int]) -> None:
        # 人机模式下，AI 思考中或轮到白棋时不接受玩家输入
        if self.board.is_over or self.ai_thinking:
            return
        if self.mode == "pve" and self.board.current != BLACK:
            return
        if self.board.place(*pos):
            if self.mode == "pve" and not self.board.is_over:
                self.ai_thinking = True
                self.think_timer = 0.0

    def _ai_move(self, dt: float) -> None:
        if not self.ai_thinking or self.board.is_over:
            return
        self.think_timer += dt
        if self.think_timer < AI_THINK_DELAY:
            return
        move = choose_move(self.board, ai_player=WHITE)
        self.ai_thinking = False
        self.think_timer = 0.0
        if move is not None:
            self.board.place(*move)

    # ---------- 绘制 ----------
    def _draw_board(self) -> None:
        pygame.draw.rect(
            self.screen, BOARD_BG,
            (X0 - MARGIN, Y0 - MARGIN, BOARD_PX + 2 * MARGIN, BOARD_PX + 2 * MARGIN),
            border_radius=12,
        )
        # 网格线
        for i in range(self.board.size):
            x = X0 + i * CELL
            y = Y0 + i * CELL
            pygame.draw.line(self.screen, LINE, (X0, y), (X0 + BOARD_PX, y), 1)
            pygame.draw.line(self.screen, LINE, (x, Y0), (x, Y0 + BOARD_PX), 1)

        # 外边框加粗
        pygame.draw.rect(
            self.screen, LINE, (X0, Y0, BOARD_PX, BOARD_PX), width=2
        )

        # 星位
        for r, c in [(3, 3), (3, 11), (11, 3), (11, 11), (7, 7)]:
            pygame.draw.circle(
                self.screen, STAR, (X0 + c * CELL, Y0 + r * CELL), 4
            )

        # 坐标
        for i in range(self.board.size):
            col_label = self.font_small.render(chr(ord("A") + i), True, TEXT_GRAY)
            row_label = self.font_small.render(str(i + 1), True, TEXT_GRAY)
            self.screen.blit(
                col_label,
                (X0 + i * CELL - col_label.get_width() // 2, Y0 + BOARD_PX + 8),
            )
            self.screen.blit(
                row_label,
                (X0 - MARGIN + 6, Y0 + i * CELL - row_label.get_height() // 2),
            )

        # 棋子
        for r in range(self.board.size):
            for c in range(self.board.size):
                piece = self.board.grid[r][c]
                if piece == EMPTY:
                    continue
                cx, cy = X0 + c * CELL, Y0 + r * CELL
                radius = int(CELL * 0.42)
                if piece == BLACK:
                    pygame.draw.circle(self.screen, BLACK_STONE, (cx, cy), radius)
                else:
                    pygame.draw.circle(self.screen, WHITE_STONE, (cx, cy), radius)
                    pygame.draw.circle(
                        self.screen, WHITE_EDGE, (cx, cy), radius, width=1
                    )
                    # 高光，让白子更有立体感
                    pygame.draw.circle(
                        self.screen, (225, 225, 225),
                        (cx - radius // 3, cy - radius // 3), radius // 4,
                    )

        # 最后一手标记
        if self.board.history and not self.board.win_line:
            last = self.board.history[-1]
            cx, cy = X0 + last.col * CELL, Y0 + last.row * CELL
            mark_color = LAST_MARK if last.player == BLACK else (200, 40, 40)
            pygame.draw.circle(self.screen, mark_color, (cx, cy), 5)

        # 获胜连线
        if self.board.win_line:
            first, last = self.board.win_line[0], self.board.win_line[-1]
            pygame.draw.line(
                self.screen,
                WIN_LINE,
                (X0 + first[1] * CELL, Y0 + first[0] * CELL),
                (X0 + last[1] * CELL, Y0 + last[0] * CELL),
                width=5,
            )

    def _fmt_time(self, seconds: float) -> str:
        seconds = int(seconds)
        return f"{seconds // 60:02d}:{seconds % 60:02d}"

    def _draw_info(self) -> None:
        # 顶部信息面板
        pygame.draw.rect(
            self.screen, PANEL, (MARGIN, 16, WIDTH - 2 * MARGIN, TOP_H - 24),
            border_radius=10,
        )

        turn = self.board.current
        if self.board.is_over:
            if self.board.winner == BLACK:
                turn_text = "黑棋获胜！"
            elif self.board.winner == WHITE:
                turn_text = "白棋获胜！"
            else:
                turn_text = "平局"
            turn_color = LAST_MARK
        else:
            turn_color = BLACK_STONE if turn == BLACK else (90, 90, 90)
            who = "黑棋" if turn == BLACK else "白棋"
            if self.mode == "pve" and turn == WHITE:
                who = "AI 思考中…" if self.ai_thinking else "白棋(AI)"
            turn_text = f"当前回合：{who}"

        title = self.font_info.render(turn_text, True, turn_color)
        self.screen.blit(title, (MARGIN + 16, 28))

        # 双方用时
        black_t = self.font_small.render(
            f"黑 {self._fmt_time(self.elapsed[BLACK])}", True, TEXT_DARK
        )
        white_t = self.font_small.render(
            f"白 {self._fmt_time(self.elapsed[WHITE])}", True, TEXT_DARK
        )
        self.screen.blit(black_t, (MARGIN + 16, 54))
        self.screen.blit(white_t, (MARGIN + 150, 54))

        # 步数（第二行右侧）
        step = self.font_small.render(
            f"步数：{self.board.move_count}", True, TEXT_GRAY
        )
        self.screen.blit(step, (WIDTH - MARGIN - step.get_width(), 50))

        # 模式（第一行右侧）
        mode_text = "人机对战" if self.mode == "pve" else "双人对战"
        mode = self.font_small.render(mode_text, True, TEXT_GRAY)
        self.screen.blit(mode, (WIDTH - MARGIN - mode.get_width(), 26))

    def _draw_toast(self) -> None:
        """在棋盘顶部居中绘制临时状态提示条，避免与信息栏文字重叠。"""
        if self.status_timer <= 0 or not self.status_msg:
            return
        msg = self.font_small.render(self.status_msg, True, (255, 255, 255))
        pad_x, pad_y = 16, 8
        box_w = msg.get_width() + 2 * pad_x
        box_h = msg.get_height() + 2 * pad_y
        box_x = WIDTH // 2 - box_w // 2
        box_y = Y0 + 12
        layer = pygame.Surface((box_w, box_h), pygame.SRCALPHA)
        pygame.draw.rect(layer, (40, 30, 20, 200), (0, 0, box_w, box_h), border_radius=18)
        self.screen.blit(layer, (box_x, box_y))
        self.screen.blit(msg, (box_x + pad_x, box_y + pad_y))

    def _draw_buttons(self, mouse: Tuple[int, int]) -> None:
        for btn in self.buttons:
            btn.draw(self.screen, self.font_btn, mouse)

    def _draw_over_overlay(self) -> None:
        if not self.board.is_over:
            return
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill(OVERLAY)
        self.screen.blit(overlay, (0, 0))

        if self.board.winner is not None:
            name = "黑棋" if self.board.winner == BLACK else "白棋"
            title = f"{name}获胜！"
        else:
            title = "平局"
        text = self.font_over.render(title, True, (255, 255, 255))
        sub = self.font_info.render("按 R 或点击“重新开始”再来一局", True, (235, 235, 235))
        self.screen.blit(
            text, (WIDTH // 2 - text.get_width() // 2, HEIGHT // 2 - 50)
        )
        self.screen.blit(
            sub, (WIDTH // 2 - sub.get_width() // 2, HEIGHT // 2 + 10)
        )

    # ---------- 主循环 ----------
    def run(self) -> None:
        running = True
        while running:
            dt = self.clock.tick(60) / 1000.0
            mouse = pygame.mouse.get_pos()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_r:
                        self._restart()
                    elif event.key == pygame.K_u:
                        self._undo()
                    elif event.key == pygame.K_e:
                        self._export()
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    for btn in self.buttons:
                        if btn.clicked(event.pos):
                            if btn.action == "undo":
                                self._undo()
                            elif btn.action == "reset":
                                self._restart()
                            elif btn.action == "export":
                                self._export()
                            elif btn.action == "switch":
                                self._switch_mode()
                            break
                    else:
                        cell = self._pixel_to_cell(*event.pos)
                        if cell is not None:
                            self._try_player_move(cell)

            # 计时：仅在对局未结束时累计当前回合用时
            if not self.board.is_over:
                self.elapsed[self.board.current] += dt

            # AI 落子
            self._ai_move(dt)

            if self.status_timer > 0:
                self.status_timer -= dt

            # 绘制
            self.screen.fill(BG)
            self._draw_info()
            self._draw_board()
            self._draw_toast()
            self._draw_buttons(mouse)
            self._draw_over_overlay()
            pygame.display.flip()

        pygame.quit()
        sys.exit(0)
