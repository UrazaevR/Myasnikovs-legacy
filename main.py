import sys
from math import ceil, floor
from random import Random, shuffle
from time import monotonic

from PyQt6.QtCore import QEasingCurve, QRectF, QSize, Qt, QTimer, QVariantAnimation, pyqtSignal
from PyQt6.QtGui import (
    QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPalette, QPen, QPixmap, QTextBlockFormat,
    QTextCharFormat, QTextCursor,
)
from PyQt6.QtPdf import QPdfDocument
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFormLayout, QFrame,
    QGraphicsScene, QGraphicsView, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QMainWindow, QMessageBox, QPushButton, QSizePolicy,
    QSpinBox, QStackedWidget, QTextBrowser, QVBoxLayout, QWidget,
)

from game import Content, Game, Player, ROOT

TITLE = "Наследие Г. В. Мясникова"
COLORS = ["#b63f36", "#306eac", "#267451", "#8d4ba1"]
STYLE = """
QWidget { color: #26251f; font: 10pt 'Segoe UI'; }
QMainWindow, QDialog, QScrollArea { background: #f4efe5; }
QLabel { background: transparent; }
QLabel[role="heading"] { font: bold 23pt 'Georgia'; }
QLabel[role="section"] { font: bold 15pt 'Georgia'; }
QLabel[role="muted"], QCheckBox { color: #55534a; }
QCheckBox::indicator {
    width: 13px; height: 13px; border: 1px solid #8c836f;
    border-radius: 3px; background: #fffdf8;
}
QCheckBox::indicator:checked {
    border: 2px solid #fffdf8; background: #325c49;
}
QLabel[role="timer"] { color: #55534a; font: bold 12pt 'Consolas'; }
QFrame#sidebar { background: #fcf9f1; border: 1px solid #dfd6c5; border-radius: 12px; }
QLineEdit, QListWidget, QTextBrowser {
    background: #fffdf8; border: 1px solid #c8c0ae; border-radius: 6px; padding: 6px;
}
QFrame#sidebar QPushButton, QPushButton {
    background: #fcf9f1; border: 1px solid #b7ad98; border-radius: 7px;
    padding: 7px 12px;
}
QFrame#sidebar QPushButton:hover, QPushButton:hover { background: #ebe2d0; }
QFrame#sidebar QPushButton[primary="true"], QPushButton[primary="true"] {
    background: #244638; color: white; border: 1px solid #244638;
    font-weight: bold; padding: 10px 15px;
}
QFrame#sidebar QPushButton[primary="true"]:hover, QPushButton[primary="true"]:hover {
    background: #325c49;
}
QFrame#sidebar QPushButton:focus, QPushButton:focus { border: 2px solid #ad642d; }
QFrame#resultHero { background: #244638; border-radius: 12px; }
QLabel[role="resultHeading"] { color: #fffdf8; font: bold 24pt 'Georgia'; }
QLabel[role="resultStatus"] { color: #f2d797; font-weight: bold; }
QFrame[resultRow="true"] { background: #fffdf8; border: 1px solid #ded5c3; border-radius: 7px; }
QFrame#sidebar QPushButton:disabled, QPushButton:disabled {
    background: #ece8df; color: #766f63; border-color: #d7cfc0;
}
QGraphicsView { background: #e8dfce; border: 1px solid #d4c7b0; }
"""


def label(text="", role="", wrap=False):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setProperty("role", role)
    widget.setWordWrap(wrap)
    return widget


def button(text, action, primary=False):
    widget = QPushButton(text)
    widget.setProperty("primary", primary)
    widget.clicked.connect(action)
    return widget


def style_picker(widget):
    palette = widget.palette()
    for role, color in (
        (QPalette.ColorRole.Base, "#fffdf8"),
        (QPalette.ColorRole.Button, "#f4efe5"),
        (QPalette.ColorRole.Window, "#f4efe5"),
        (QPalette.ColorRole.Text, "#26251f"),
        (QPalette.ColorRole.WindowText, "#26251f"),
        (QPalette.ColorRole.ButtonText, "#464336"),
        (QPalette.ColorRole.Highlight, "#325c49"),
        (QPalette.ColorRole.HighlightedText, "#ffffff"),
    ):
        palette.setColor(role, QColor(color))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor("#9b9384"))
    widget.setPalette(palette)
    widget.setMinimumHeight(32)


class DieReel(QWidget):
    settled = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setFixedSize(124, 82)
        self.face_font = QFont("Segoe UI", 35, QFont.Weight.Bold)
        self.position = 0.0
        self.show_face = False
        self.spin_animation = QVariantAnimation(self, duration=760)
        self.spin_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.spin_animation.valueChanged.connect(self.set_position)
        self.spin_animation.finished.connect(self.finish_spin)
        self.reset()

    def reset(self):
        self.spin_animation.stop()
        self.position = 0.0
        self.show_face = False
        self.setAccessibleName("Кость ещё не брошена")
        self.update()

    def spin(self, face):
        start = int(self.position) % 6
        target = start + 12 + (face - 1 - start) % 6
        self.show_face = True
        self.setAccessibleName("Кость катится")
        self.spin_animation.setStartValue(float(start))
        self.spin_animation.setEndValue(float(target))
        self.set_position(float(start))
        self.spin_animation.start()

    def set_position(self, position):
        self.position = position
        self.update()

    def finish_spin(self):
        self.setAccessibleName(f"Выпало {int(self.position) % 6 + 1}")
        self.settled.emit()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setFont(self.face_font)
        window = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        outline = QPainterPath()
        outline.addRoundedRect(window, 10, 10)
        paper = QColor("#fffdf8")
        painter.fillPath(outline, paper)
        painter.save()
        painter.setClipPath(outline)
        painter.setPen(QColor("#244638"))

        if self.show_face:
            step = 61
            center = window.center().y()
            first = floor(self.position)
            for index in range(first - 1, first + 3):
                top = center + (index - self.position) * step - step / 2
                row = QRectF(window.left(), top, window.width(), step)
                painter.drawText(row, Qt.AlignmentFlag.AlignCenter, str(index % 6 + 1))

            shade = QLinearGradient(window.topLeft(), window.bottomLeft())
            shade.setColorAt(0, QColor("#e4dac8"))
            shade.setColorAt(0.26, QColor(255, 253, 248, 0))
            shade.setColorAt(0.74, QColor(255, 253, 248, 0))
            shade.setColorAt(1, QColor("#e4dac8"))
            painter.fillRect(window, shade)
        else:
            painter.drawText(window, Qt.AlignmentFlag.AlignCenter, "—")

        painter.restore()
        painter.strokePath(outline, QPen(QColor("#c8bda8")))


class Board(QGraphicsView):
    def __init__(self, content):
        super().__init__()
        self.content = content
        width, height = content.size
        self.surface = QGraphicsScene(0, 0, width, height, self)
        self.setScene(self.surface)
        self.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.board_rect = self.surface.sceneRect()
        self.pdf = None
        self.rendered_board = None
        self.rendered_size = QSize()
        if content.board.suffix.lower() == ".pdf":
            self.pdf = QPdfDocument(self)
            if self.pdf.load(str(content.board)) != QPdfDocument.Error.None_ or not self.pdf.pageCount():
                raise ValueError("Не удалось открыть PDF игрового поля.")
        else:
            self.raster_board = QPixmap(str(content.board))
            if self.raster_board.isNull():
                raise ValueError("Не удалось открыть изображение поля.")
        for space in content.route:
            x, y = space.center
            area = self.surface.addEllipse(x - 31, y - 31, 62, 62, QPen(Qt.PenStyle.NoPen), QColor(0, 0, 0, 0))
            area.setToolTip(f"{space.label} · {content.cards[space.cards[0]].title}")
        self.markers = []

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fitInView(self.surface.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def drawBackground(self, painter, exposed):
        super().drawBackground(painter, exposed)
        if not exposed.intersects(self.board_rect):
            return
        if self.pdf is None:
            painter.drawPixmap(self.board_rect, self.raster_board, QRectF(self.raster_board.rect()))
            return

        # The painter's device transform includes view scaling and the screen's pixel ratio.
        pixels = painter.deviceTransform().mapRect(self.board_rect)
        size = QSize(max(1, ceil(pixels.width())), max(1, ceil(pixels.height())))
        if self.rendered_size != size:
            self.rendered_board = self.pdf.render(0, size)
            self.rendered_size = size
        painter.drawImage(self.board_rect, self.rendered_board, QRectF(self.rendered_board.rect()))

    def show_players(self, players, active=-1, moving=None):
        for marker in self.markers:
            self.surface.removeItem(marker)
        self.markers.clear()
        radius = 16
        offsets = [(-18, -18), (18, -18), (-18, 18), (18, 18)]
        for i, player in enumerate(players):
            pos = moving if moving is not None and i == active else player.position
            x, y = self.content.start if pos == -1 else self.content.route[pos].center
            dx, dy = offsets[i]
            x, y = x + dx, y + dy
            ring = QPen(QColor("#fefaeb"), 3 if i == active else 2)
            marker = self.surface.addEllipse(
                x - radius, y - radius, 2 * radius, 2 * radius, ring, QColor(player.color)
            )
            marker.setZValue(1)
            marker.setToolTip(player.name)
            number = self.surface.addSimpleText(str(i + 1), QFont("Segoe UI", 12, QFont.Weight.Bold))
            number.setBrush(QColor("white"))
            number.setZValue(2)
            number.setPos(x - number.boundingRect().width() / 2, y - number.boundingRect().height() / 2)
            number.setToolTip(player.name)
            self.markers.extend((marker, number))


class CardDialog(QDialog):
    def __init__(self, parent, card, done, *, dismissible=False):
        super().__init__(parent, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.dismissible = dismissible
        self.drag_offset = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setWindowTitle(card.title)
        screen = parent.screen()
        available = screen.availableGeometry()
        height = min(780, available.height() - 48)
        width = min(round(height * 0.69), available.width() - 40)
        self.setFixedSize(width, height)
        frame = self.frameGeometry()
        frame.moveCenter(available.center())
        self.move(frame.topLeft())

        margin = 12
        spacing = 10
        button_height = 56
        layout = QVBoxLayout(self)
        layout.setContentsMargins(margin, margin, margin, margin)
        layout.setSpacing(spacing)

        canvas = label("Изображение карточки недоступно.")
        canvas.setAccessibleName(card.title)
        canvas.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        canvas.setAlignment(Qt.AlignmentFlag.AlignCenter)
        art = QPixmap(str(card.image))
        if not art.isNull():
            ratio = screen.devicePixelRatio()
            image_size = QSize(
                round((width - 2 * margin) * ratio),
                round((height - 2 * margin - spacing - button_height) * ratio),
            )
            image = art.scaled(
                image_size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
            )
            image.setDevicePixelRatio(ratio)
            canvas.setPixmap(image)
        layout.addWidget(canvas, 1)

        proceed = button(done, self.accept, primary=True)
        proceed.setFixedHeight(button_height)
        proceed.setCursor(Qt.CursorShape.ArrowCursor)
        proceed.setDefault(True)
        proceed.setStyleSheet("font-size: 12pt;")
        layout.addWidget(proceed)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self.drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.drag_offset is not None and event.button() == Qt.MouseButton.LeftButton:
            self.drag_offset = None
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def reject(self):
        if self.dismissible:
            super().reject()


class Confetti(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        rng = Random()
        colors = [QColor(color) for color in ("#ebbf58", "#d47742", "#6aa888", "#75a5ca", "#a262a4")]
        self.pieces = [
            (rng.random(), rng.uniform(-0.14, 0.14), rng.uniform(0.4, 1.22),
             rng.uniform(0, 210), rng.uniform(4, 9), rng.choice(colors))
            for _ in range(52)
        ]
        self.animation = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=2400)
        self.animation.valueChanged.connect(self.update_frame)
        self.animation.finished.connect(self.hide)
        self.progress = 0.0

    def update_frame(self, progress):
        self.progress = progress
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setOpacity(0.85 * min(1.0, (1.0 - self.progress) * 4))
        for origin, drift, speed, angle, size, color in self.pieces:
            x = (origin + drift * self.progress) * self.width()
            y = (speed * self.progress ** 1.35 - origin * 0.22) * self.height()
            painter.save()
            painter.translate(x, y)
            painter.rotate(angle + self.progress * 300)
            painter.setBrush(color)
            painter.drawRoundedRect(QRectF(-size / 2, -size / 3, size, size * 0.66), 1, 1)
            painter.restore()


class ResultsDialog(QDialog):
    def __init__(self, parent, game):
        super().__init__(parent)
        self.confetti = None
        self.setWindowTitle("Итоги партии")
        self.setMinimumWidth(475)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(11)

        winner = game.players[game.finish_order[0]] if game.finish_order else None
        hero = QFrame(objectName="resultHero")
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(24, 19, 24, 19)
        hero_layout.setSpacing(7)
        status = "Победитель партии" if winner else "Итоги партии"
        headline = winner.name if winner else "Время вышло"
        for widget in (label(status, "resultStatus"), label(headline, "resultHeading", True)):
            widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
            hero_layout.addWidget(widget)
        layout.addWidget(hero)

        if winner:
            note = ("Вы все молодцы! Вместе вы открыли новые страницы истории Пензенского края. "
                    "Пусть знакомые улицы и памятники теперь рассказывают вам чуть больше.")
        else:
            note = ("Вы все молодцы! За эту партию вы успели познакомиться с достопримечательностями "
                    "родного края. Спасибо, что прошли часть маршрута вместе.")
        message = label(note, wrap=True)
        message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(message)
        outcome = game.end_reason + "." if winner else "До финиша никто не добрался."
        summary = label(outcome, "muted", True)
        summary.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(summary)

        order = game.finish_order + [i for i in range(len(game.players)) if i not in game.finish_order]
        for place, index in enumerate(order, 1):
            player = game.players[index]
            row = QFrame()
            row.setProperty("resultRow", True)
            line = QHBoxLayout(row)
            line.setContentsMargins(12, 7, 12, 7)
            rank = f"{place}-е место" if index in game.finish_order else "В пути"
            rank_label = label(rank, "muted")
            rank_label.setMinimumWidth(70)
            line.addWidget(rank_label)
            line.addWidget(label(player.name, wrap=True), 1)
            line.addWidget(label(f"Карточек {len(player.collected)}", "muted"))
            layout.addWidget(row)

        close_button = button("Вернуться к полю", self.accept, primary=True)
        layout.addWidget(close_button)
        if winner:
            self.confetti = Confetti(self)
            self.confetti.raise_()
            QTimer.singleShot(0, self.start_confetti)

    def start_confetti(self):
        self.confetti.setGeometry(self.rect())
        self.confetti.show()
        self.confetti.animation.start()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.confetti:
            self.confetti.setGeometry(self.rect())


class Window(QMainWindow):
    def __init__(self, content):
        super().__init__()
        self.content = content
        self.game = None
        self.deadline = None
        self.last_move = None
        self.animation = QTimer(self, interval=95)
        self.animation.timeout.connect(self.animate_step)
        self.clock = QTimer(self, interval=200)
        self.clock.timeout.connect(self.check_time)
        self.setWindowTitle(TITLE)
        self.resize(1240, 850)
        self.setMinimumSize(820, 650)

        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(14)
        header = QHBoxLayout()
        heading = QVBoxLayout()
        heading.setSpacing(3)
        heading.addWidget(label(TITLE, "heading"))
        heading.addWidget(label("Настольная игра Карины Змеевой", "muted"))
        header.addLayout(heading, 1)
        self.timer_text = label("", "timer")
        header.addWidget(self.timer_text)
        header.addWidget(button("Правила", self.show_rules))
        self.reset_button = button("Новая партия", self.reset)
        self.reset_button.hide()
        header.addWidget(self.reset_button)
        layout.addLayout(header)

        body = QHBoxLayout()
        body.setSpacing(16)
        self.board = Board(content)
        body.addWidget(self.board, 1)
        sidebar = QFrame(objectName="sidebar")
        sidebar.setFixedWidth(308)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(16, 16, 16, 16)
        self.pages = QStackedWidget()
        self.pages.addWidget(self.setup_page())
        self.pages.addWidget(self.play_page())
        sidebar_layout.addWidget(self.pages)
        body.addWidget(sidebar)
        layout.addLayout(body, 1)

        footer = QHBoxLayout()
        footer.addWidget(label("Пенза и Пензенская область  /  1961–1986", "muted"), 1)
        footer.addWidget(label("2–4 игрока за одним компьютером", "muted"))
        layout.addLayout(footer)

    def setup_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(label("Новая партия", "section"))
        layout.addWidget(label("Введите имена в порядке ходов или определите очередь жребием.", "muted", True))
        layout.addSpacing(8)
        form = QFormLayout()
        self.count = QComboBox()
        style_picker(self.count)
        self.count.addItems(["2", "3", "4"])
        form.addRow("Игроков", self.count)
        self.names = []
        for i in range(4):
            player_name = QLineEdit()
            player_name.setPlaceholderText(f"Игрок {i + 1}")
            player_name.setMaxLength(24)
            form.addRow(label(f"Игрок {i + 1}"), player_name)
            self.names.append(player_name)
        self.count.currentIndexChanged.connect(
            lambda index: [form.setRowVisible(name, i < index + 2) for i, name in enumerate(self.names)]
        )
        for name in self.names[2:]:
            form.setRowVisible(name, False)
        self.minutes = QSpinBox()
        style_picker(self.minutes)
        self.minutes.setRange(0, 180)
        self.minutes.setSpecialValueText("Без ограничения")
        self.minutes.setSuffix(" мин")
        form.addRow("Время игры", self.minutes)
        layout.addLayout(form)
        self.draw_order = QCheckBox("Определить очередь жребием")
        layout.addWidget(self.draw_order)
        layout.addSpacing(10)
        layout.addWidget(button("Начать игру", self.start, primary=True))
        layout.addStretch()
        return page

    def play_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        self.turn = label("", "section", True)
        self.turn.setMaximumHeight(68)
        layout.addWidget(self.turn)
        self.status = label("", "muted", True)
        self.status.setMinimumHeight(52)
        layout.addWidget(self.status)
        self.die = DieReel()
        self.die.settled.connect(self.begin_movement)
        layout.addWidget(self.die, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.roll_button = button("Бросить кость", self.roll, primary=True)
        layout.addWidget(self.roll_button)
        layout.addSpacing(9)
        layout.addWidget(label("Игроки и карточки", "section"))
        self.rows = []
        for i in range(4):
            row = QWidget()
            line = QHBoxLayout(row)
            line.setContentsMargins(0, 3, 0, 3)
            chip = label(str(i + 1))
            chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
            chip.setFixedSize(24, 24)
            chip.setStyleSheet(f"background: {COLORS[i]}; color: white; border-radius: 12px; font-weight: bold;")
            summary = label("", wrap=True)
            summary.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            collection = button("0", lambda _, index=i: self.show_collection(index))
            collection.setToolTip("Открыть собранные карточки")
            line.addWidget(chip)
            line.addWidget(summary, 1)
            line.addWidget(collection)
            layout.addWidget(row)
            self.rows.append((row, summary, collection))
        layout.addStretch()
        return page

    def start(self):
        names = [field.text().strip() or f"Игрок {i + 1}" for i, field in enumerate(self.names[:int(self.count.currentText())])]
        if self.draw_order.isChecked():
            shuffle(names)
        self.game = Game(self.content, [Player(name, color) for name, color in zip(names, COLORS)])
        self.last_move = None
        self.die.reset()
        minutes = self.minutes.value()
        self.deadline = monotonic() + minutes * 60 if minutes else None
        self.pages.setCurrentIndex(1)
        self.reset_button.show()
        self.refresh()
        if self.deadline is not None:
            self.clock.start()
            self.check_time()
        self.roll_button.setFocus()

    def reset(self):
        if not self.game.end_reason:
            reply = QMessageBox.question(self, "Новая партия", "Завершить текущую партию и вернуться к настройкам?")
            if reply != QMessageBox.StandardButton.Yes:
                return
        self.clock.stop()
        self.deadline = None
        self.game = None
        self.board.show_players([])
        self.timer_text.clear()
        self.reset_button.hide()
        self.pages.setCurrentIndex(0)

    def roll(self):
        if self.deadline is not None and monotonic() >= self.deadline:
            self.check_time()
            return
        self.roll_button.setEnabled(False)
        self.reset_button.setEnabled(False)
        self.last_move = self.game.roll()
        self.status.setText("Кость катится…")
        self.die.spin(self.last_move.steps)

    def begin_movement(self):
        self.status.setText("Фишка движется по маршруту…")
        self.animated_position = self.last_move.start
        self.animation.start()

    def animate_step(self):
        self.animated_position += 1
        self.board.show_players(self.game.players, self.game.current, self.animated_position)
        if self.animated_position >= self.last_move.target:
            self.animation.stop()
            self.show_move_card()

    def show_move_card(self):
        move = self.last_move
        card = self.content.cards[move.card]
        done = "Продолжить ход" if card.effect == "extra" else "Передать ход"
        CardDialog(self, card, done).exec()
        self.game.confirm()
        self.reset_button.setEnabled(True)
        if self.deadline is not None and monotonic() >= self.deadline:
            self.game.time_up()
        self.refresh()
        if self.game.end_reason:
            self.show_results()
        else:
            self.roll_button.setFocus()

    def check_time(self):
        remaining = max(0, ceil(self.deadline - monotonic()))
        minutes, seconds = divmod(remaining, 60)
        self.timer_text.setText(f"{minutes:02d}:{seconds:02d}")
        if remaining == 0 and self.game.pending is None and not self.game.end_reason:
            self.game.time_up()
            self.refresh()
            self.show_results()

    def refresh(self):
        game = self.game
        self.board.show_players(game.players, game.current if not game.end_reason else -1)
        self.roll_button.setEnabled(not game.end_reason)
        self.turn.setText("Партия завершена" if game.end_reason else f"Ходит {game.player.name}")
        if game.end_reason:
            self.status.setText(game.end_reason + ".")
        elif self.last_move:
            move = self.last_move
            effect = self.content.cards[move.card].effect
            text = "Дополнительный бросок." if effect == "extra" else "Бросьте кость, чтобы сделать ход."
            self.status.setText(text)
        else:
            self.status.setText("Бросьте кость, чтобы сделать первый ход.")
        for index, (row, summary, collection) in enumerate(self.rows):
            row.setVisible(index < len(game.players))
            if index < len(game.players):
                player = game.players[index]
                if player.position == game.finish:
                    location = "Финиш"
                elif player.position == -1:
                    location = "Старт"
                else:
                    place = self.content.route[player.position].label
                    location = f"Клетка {place.lower()}"
                summary.setText(f"{player.name}\n{location}")
                collection.setText(str(len(player.collected)))
                collection.setEnabled(bool(player.collected))

    def show_collection(self, index):
        player = self.game.players[index]
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Карточки игрока {player.name}")
        dialog.resize(475, 360)
        layout = QVBoxLayout(dialog)
        layout.addWidget(label(f"Карточки игрока {player.name}", "section", True))
        items = QListWidget()
        for key in player.collected:
            items.addItem(self.content.cards[key].title)
        items.setCurrentRow(0)
        layout.addWidget(items)

        def open_card():
            key = player.collected[items.currentRow()]
            CardDialog(dialog, self.content.cards[key], "Закрыть", dismissible=True).exec()

        items.itemDoubleClicked.connect(lambda _: open_card())
        layout.addWidget(button("Открыть карточку", open_card, primary=True))
        dialog.exec()

    def show_rules(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Правила игры")
        dialog.resize(750, min(760, self.screen().availableGeometry().height() - 65))
        dialog.setMinimumSize(470, 380)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        rules = QTextBrowser()
        rules.setStyleSheet(
            "QTextBrowser { background: #fffdf8; color: #302f29; padding: 0; }"
        )
        rules.setFont(QFont("Segoe UI", 11))
        rules.setMarkdown((ROOT / "rules.md").read_text(encoding="utf-8"))
        document = rules.document()
        document.setDocumentMargin(24)
        block = document.begin()
        while block.isValid():
            cursor = QTextCursor(block)
            style = block.blockFormat()
            level = style.headingLevel()
            if level:
                title = QTextCharFormat()
                title.setFont(QFont("Georgia", {1: 24, 2: 16}.get(level, 12), QFont.Weight.Bold))
                title.setForeground(QColor("#244638"))
                cursor.select(QTextCursor.SelectionType.BlockUnderCursor)
                cursor.mergeCharFormat(title)
                cursor.clearSelection()
                style.setTopMargin(0 if level == 1 else 18)
                style.setBottomMargin(7)
            else:
                style.setLineHeight(132, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
            cursor.setBlockFormat(style)
            block = block.next()
        rules.verticalScrollBar().setValue(0)
        layout.addWidget(rules, 1)
        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(button("Закрыть", dialog.accept, primary=True))
        layout.addLayout(actions)
        dialog.exec()

    def show_results(self):
        self.clock.stop()
        ResultsDialog(self, self.game).exec()


def main():
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(str(ROOT / 'assets' / 'icon.ico')))
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    try:
        window = Window(Content.load())
    except (OSError, ValueError, KeyError, TypeError) as error:
        QMessageBox.critical(None, TITLE, f"Ошибка загрузки игры.\n{error}")
        return 1
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
