import sys
from pathlib import Path
from time import perf_counter as now

import torch
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QApplication, QPushButton, QWidget

from computer import net_move
from dataset import encode, legal_mask
from model import TicTacToeNet
from ttt_minimax import _WIN_LINES, check_win

BG, PANEL, HOVER, FAINT = "#12151a", "#1c2129", "#262d37", "#3a4350"
MUTED, TEXT = "#96a0ae", "#eef1f5"
NET, UP, DOWN = "#4fd69c", "#5aa9ff", "#ff7d5c"

WIDTH, HEIGHT = 1210, 670
BOARD_X, BOARD_Y, CELL = 40, 136, 120
LAYER_X = [570, 745, 920, 1055]
LAYER_SIZES = [18, 64, 64, 9]

# when each part of the animation starts and ends, in seconds
READ, TO_LAYER_1, TO_LAYER_2, TO_SCORES, SCORING = (0, .4), (.35, 1.0), (.95, 1.6), (1.55, 2.2), (2.1, 2.7)
POP = 0.28

OTHER = {'X': 'O', 'O': 'X'}

BUTTON_STYLE = f"""
QPushButton {{ background: {PANEL}; color: {TEXT}; border: 1px solid {FAINT};
               border-radius: 8px; font: 14px 'Segoe UI'; }}
QPushButton:hover, QPushButton:focus {{ background: {HOVER}; border-color: {NET}; }}
"""


def clamp(x):
    return max(0.0, min(1.0, x))


def ease(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def tint(color, alpha):
    color = QColor(color)
    color.setAlphaF(clamp(alpha))
    return color


def node_y(layer, i):
    if layer == 0:
        return 140 + i * 24 + (34 if i >= 9 else 0)
    if layer == 3:
        return 150 + i * 56
    return 136 + i * 7.5


def strongest(signals, count):
    """The biggest signals as (strength 0-1, color, source, target), weakest first."""
    values, order = signals.abs().flatten().topk(count)
    top = values[0].item() or 1
    lines = []
    for value, k in zip(values.tolist(), order.tolist()):
        if value > 0:
            target, source = divmod(k, signals.shape[1])
            lines.append((value / top, UP if signals[target, source] > 0 else DOWN, source, target))
    return lines[::-1]


@torch.no_grad()
def think(net, board, turn):
    """Run the net one layer at a time, keeping everything needed to draw it."""
    x = torch.tensor(encode(board, turn), dtype=torch.float32)
    legal = torch.tensor(legal_mask(board), dtype=torch.bool)
    h1 = torch.relu(net.layer1(x))
    h2 = torch.relu(net.layer2(h1))
    scores = net.layer3(h2).masked_fill(~legal, -1e9)

    # signal on a connection = its weight * the value flowing into it
    into_scores = net.layer3.weight * h2 * legal.unsqueeze(1)
    return {
        "values": [x.tolist(), h1.tolist(), h2.tolist()],
        "lines": [strongest(net.layer1.weight * x, 80), strongest(net.layer2.weight * h1, 80),
                  strongest(into_scores, 80)],
        "into": {i: [(s, c, src, i) for s, c, src, _ in strongest(into_scores[i:i + 1], 64)]
                 for i in range(9) if legal[i]},
        "probs": torch.softmax(scores, dim=0).tolist(),
        "pick": net_move(net, board, turn),
    }


class Game(QWidget):
    def __init__(self, net):
        super().__init__()
        self.net = net
        self.setWindowTitle("Tic-tac-toe vs the neural net")
        self.setFixedSize(WIDTH, HEIGHT)
        self.setMouseTracking(True)
        self.setStyleSheet(BUTTON_STYLE)
        for x, label, human in ((40, "New game: you start", 'X'), (225, "New game: net starts", 'O')):
            button = QPushButton(label, self)
            button.setGeometry(x, 550, 175, 42)
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(lambda _, h=human: self.new_game(h))
        self.timer = QTimer(self, interval=16)
        self.timer.timeout.connect(self.tick)
        self.new_game('X')

    def new_game(self, human):
        self.board = [' '] * 9
        self.placed = [0.0] * 9
        self.human, self.computer = human, OTHER[human]
        self.thought, self.thinking = None, False
        self.hover_cell = self.hover_score = None
        if human == 'O':
            self.start_thinking()
        self.timer.start()
        self.update()

    def winning_line(self):
        for line in _WIN_LINES:
            if self.board[line[0]] != ' ' and len({self.board[i] for i in line}) == 1:
                return line
        return ()

    def finished(self):
        return check_win(self.board) is not None or ' ' not in self.board

    def playable(self, cell):
        return cell is not None and not self.thinking and not self.finished() and self.board[cell] == ' '

    def place(self, square, piece):
        self.board[square] = piece
        self.placed[square] = now()
        self.timer.start()

    def start_thinking(self):
        self.thought, self.thinking = think(self.net, self.board, self.computer), True
        self.started, self.hover_score = now(), None
        self.timer.start()

    def tick(self):
        if self.thinking and now() - self.started >= SCORING[1]:
            self.thinking = False
            self.place(self.thought["pick"], self.computer)
        if not self.thinking and now() - max(self.placed) > POP:
            self.timer.stop()
        self.update()

    def progress(self, phase):
        if not self.thought:
            return 0.0
        return clamp((now() - self.started - phase[0]) / (phase[1] - phase[0]))

    def status(self):
        if check_win(self.board):
            return "You win!" if check_win(self.board) == self.human else "Net wins"
        if ' ' not in self.board:
            return "Draw"
        if not self.thinking:
            return f"Net chose {self.thought['pick'] + 1}. Your turn" if self.thought else "Your turn"
        if self.progress(TO_LAYER_1) == 0:
            return "Reading the board"
        return "Scoring each square" if self.progress(SCORING) > 0 else "Net is thinking"

    def mousePressEvent(self, event):
        cell = self.cell_at(event.position())
        if event.button() == Qt.LeftButton and self.playable(cell):
            self.place(cell, self.human)
            if not self.finished():
                self.start_thinking()
            self.update()

    def mouseMoveEvent(self, event):
        pos = event.position()
        self.hover_cell = self.cell_at(pos)
        row = round((pos.y() - node_y(3, 0)) / 56)
        on_scores = self.thought and not self.thinking and pos.x() > LAYER_X[3] - 20
        self.hover_score = row if on_scores and row in self.thought["into"] else None
        self.setCursor(Qt.PointingHandCursor if self.playable(self.hover_cell) else Qt.ArrowCursor)
        self.update()

    def cell_at(self, pos):
        col, row = (pos.x() - BOARD_X) // CELL, (pos.y() - BOARD_Y) // CELL
        return int(row * 3 + col) if 0 <= col < 3 and 0 <= row < 3 else None

    def paintEvent(self, _):
        self.p = QPainter(self)
        self.p.setRenderHint(QPainter.Antialiasing)
        self.p.fillRect(self.rect(), QColor(BG))
        self.draw_board()
        self.draw_network()
        self.p.end()

    def text(self, x, y, text, size=13, color=MUTED, align="center", bold=False):
        font = QFont("Segoe UI")
        font.setPixelSize(size)
        font.setWeight(QFont.DemiBold if bold else QFont.Normal)
        self.p.setFont(font)
        self.p.setPen(QColor(color))
        left = {"left": x, "center": x - 300, "right": x - 600}[align]
        flag = {"left": Qt.AlignLeft, "center": Qt.AlignHCenter, "right": Qt.AlignRight}[align]
        self.p.drawText(QRectF(left, y - 25, 600, 50), flag | Qt.AlignVCenter, str(text))

    def glow(self, x, y, radius, color, alpha):
        gradient = QRadialGradient(x, y, radius)
        gradient.setColorAt(0, tint(color, alpha))
        gradient.setColorAt(1, tint(color, 0))
        self.dot(x, y, radius, gradient)

    def dot(self, x, y, radius, fill):
        self.p.setPen(Qt.NoPen)
        self.p.setBrush(fill)
        self.p.drawEllipse(QPointF(x, y), radius, radius)

    def draw_board(self):
        self.text(BOARD_X, 52, self.status(), 27, TEXT, "left", bold=True)
        self.text(BOARD_X, 90, f"You are {self.human}, the net is {self.computer}", 15, align="left")
        shown = ease(self.progress(SCORING))
        line = self.winning_line()

        for i, piece in enumerate(self.board):
            x, y = BOARD_X + i % 3 * CELL, BOARD_Y + i // 3 * CELL
            box = QRectF(x + 4, y + 4, CELL - 8, CELL - 8)
            picked = shown > 0 and i == self.thought["pick"]
            scored = shown > 0 and i in self.thought["into"] and (piece == ' ' or picked)
            self.p.setPen(QPen(tint(NET, shown), 2) if picked else Qt.NoPen)
            self.p.setBrush(QColor(HOVER if i == self.hover_cell and self.playable(i) else PANEL))
            self.p.drawRoundedRect(box, 10, 10)
            if scored:
                self.p.setBrush(tint(NET, self.thought["probs"][i] * shown * 0.45))
                self.p.drawRoundedRect(box, 10, 10)
                self.text(x + CELL - 16, y + 22, f"{self.thought['probs'][i] * shown:.0%}", 13, TEXT, "right")
            self.text(x + 16, y + 22, i + 1, 12, align="left")
            if piece != ' ':
                self.draw_piece(x + CELL / 2, y + CELL / 2 + 6, i, piece, i in line, line)

        self.text(BOARD_X, 519, "% = how strongly the net prefers a square, not its chance of winning",
                  12, align="left")

    def draw_piece(self, x, y, i, piece, winning, line):
        color = NET if piece == self.computer else TEXT
        t = clamp((now() - self.placed[i]) / POP)
        size = 1 + 2.7 * (t - 1) ** 3 + 1.7 * (t - 1) ** 2  # overshoots slightly, then settles
        if winning:
            self.glow(x, y, 62, color, 0.35 * t)
        self.p.save()
        self.p.translate(x, y)
        self.p.scale(size, size)
        self.p.setOpacity(t * (0.35 if line and not winning else 1))
        self.p.setPen(QPen(QColor(color), 9, Qt.SolidLine, Qt.RoundCap))
        self.p.setBrush(Qt.NoBrush)
        if piece == 'X':
            self.p.drawLine(QPointF(-25, -25), QPointF(25, 25))
            self.p.drawLine(QPointF(-25, 25), QPointF(25, -25))
        else:
            self.p.drawEllipse(QPointF(0, 0), 28, 28)
        self.p.restore()

    def draw_network(self):
        t = self.thought
        scoring = ease(self.progress(SCORING))
        if t:
            for layer, phase in enumerate((TO_LAYER_1, TO_LAYER_2)):
                self.draw_signals(layer, t["lines"][layer], self.progress(phase))
            focus = t["pick"] if self.hover_score is None else self.hover_score
            self.draw_signals(2, t["lines"][2], self.progress(TO_SCORES), 1 - scoring)
            self.draw_signals(2, t["into"][focus], 1 if scoring else 0, scoring)

        arrivals = [READ, (.9, 1.1), (1.5, 1.7)]
        titles = [("Board", "18 inputs"), ("Layer 1", "64 neurons"), ("Layer 2", "64 neurons"),
                  ("Scores", "9 outputs")]
        for layer, (title, subtitle) in enumerate(titles):
            lit = ease(self.progress(arrivals[layer])) if layer < 3 else 0
            values = t["values"][layer] if t and layer < 3 else [0] * LAYER_SIZES[layer]
            if layer in (1, 2) and lit:
                subtitle = f"{sum(v > 0 for v in values)} of 64 active"
            self.text(LAYER_X[layer], 52, title, 17, TEXT, bold=True)
            self.text(LAYER_X[layer], 78, subtitle, 13)
            if layer < 3:
                self.draw_neurons(layer, values, lit)

        self.text(LAYER_X[0] + 8, 114, "Net's pieces", 13, NET, "right")
        self.text(LAYER_X[0] + 8, 364, "Your pieces", 13, TEXT, "right")
        self.draw_scores(scoring)

        self.text(LAYER_X[0] - 65, 640, "Strongest signals:", 13, align="left")
        self.text(LAYER_X[0] + 50, 640, "blue pushes up", 13, UP, "left")
        self.text(LAYER_X[0] + 156, 640, "orange pushes down", 13, DOWN, "left")
        if t and not self.thinking:
            self.text(LAYER_X[0] + 292, 640, "Hover over a score to see what led to it", 13, align="left")

    def draw_neurons(self, layer, values, lit):
        x, top = LAYER_X[layer], max(values) or 1
        for i, value in enumerate(values):
            y, level = node_y(layer, i), lit * value / top
            color = TEXT if layer == 0 and i >= 9 else NET
            radius = 7 if layer == 0 else 2.3 + 1.5 * level
            if level > 0.3:
                self.glow(x, y, radius * 3, color, 0.4 * level)
            self.dot(x, y, radius, QColor(FAINT))
            if level > 0:
                self.dot(x, y, radius, tint(color, 0.3 + 0.7 * level))
            if layer == 0:
                self.text(x - 16, y, i % 9 + 1, 12, align="right")

    def draw_scores(self, shown):
        t, x = self.thought, LAYER_X[3]
        for i in range(9):
            y = node_y(3, i)
            legal = shown > 0 and i in t["into"]
            prob = t["probs"][i] * shown if legal else 0
            picked = legal and i == t["pick"]
            if picked:
                self.glow(x, y, 30, NET, 0.45 * shown)
            self.dot(x, y, 12, QColor(FAINT))
            self.dot(x, y, 12, tint(NET, prob))
            if picked or i == self.hover_score:
                self.p.setPen(QPen(tint(TEXT, shown), 2))
                self.p.setBrush(Qt.NoBrush)
                self.p.drawEllipse(QPointF(x, y), 13, 13)
            self.text(x, y, i + 1, 12, BG if prob > 0.5 else TEXT, bold=True)
            if legal:
                self.p.setPen(Qt.NoPen)
                self.p.setBrush(QColor(NET))
                bar = 3 + 65 * prob
                self.p.drawRoundedRect(QRectF(x + 24, y - 4, bar, 8), 3, 3)
                self.text(x + 32 + bar, y, f"{prob:.0%}", 14, TEXT, "left", bold=picked)
            elif shown > 0:
                self.text(x + 24, y, "taken", 13, align="left")

    def draw_signals(self, layer, lines, progress, alpha=1.0):
        if progress <= 0 or alpha <= 0:
            return
        x0, x1 = LAYER_X[layer], LAYER_X[layer + 1]
        mid, t = (x0 + x1) / 2, ease(progress)
        front = x0 * (1 - t) ** 3 + 3 * mid * t * (1 - t) + x1 * t ** 3
        self.p.save()
        self.p.setClipRect(QRectF(x0, 0, front - x0, HEIGHT))
        self.p.setBrush(Qt.NoBrush)
        for strength, color, source, target in lines:
            y0, y1 = node_y(layer, source), node_y(layer + 1, target)
            path = QPainterPath(QPointF(x0, y0))
            path.cubicTo(mid, y0, mid, y1, x1, y1)
            if strength > 0.6:
                self.p.setPen(QPen(tint(color, 0.16 * alpha), 6))
                self.p.drawPath(path)
            self.p.setPen(QPen(tint(color, (0.1 + 0.75 * strength ** 1.3) * alpha), 0.6 + 1.4 * strength))
            self.p.drawPath(path)
        self.p.restore()
        if progress < 1:
            for strength, color, source, target in lines[-30:]:
                y0, y1 = node_y(layer, source), node_y(layer + 1, target)
                y = y0 + (y1 - y0) * t * t * (3 - 2 * t)
                self.glow(front, y, 9, color, 0.8 * strength)
                self.dot(front, y, 1.8, QColor(TEXT))


def main():
    path = Path(__file__).parent / "model.pt"
    if not path.exists():
        sys.exit("model.pt not found. Run train.py first.")
    net = TicTacToeNet()
    net.load_state_dict(torch.load(path, weights_only=True))

    app = QApplication(sys.argv)
    window = Game(net)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
