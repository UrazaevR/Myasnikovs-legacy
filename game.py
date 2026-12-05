"""Game content and rules, independent of the Qt interface."""

import json
from dataclasses import dataclass, field
from pathlib import Path
from random import Random

ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Card:
    title: str
    effect: str
    image: Path


@dataclass(frozen=True)
class Space:
    label: str
    center: tuple[int, int]
    cards: tuple[str, ...]


@dataclass(frozen=True)
class Content:
    board: Path
    size: tuple[int, int]
    start: tuple[int, int]
    route: tuple[Space, ...]
    cards: dict[str, Card]

    @classmethod
    def load(cls, root=ROOT):
        data = json.loads((root / "content.json").read_text(encoding="utf-8"))
        cards = {
            key: Card(item["title"], item["effect"], root / item["image"])
            for key, item in data["cards"].items()
        }
        route = tuple(
            Space(item["label"], tuple(item["center"]), tuple(item["cards"]))
            for item in data["route"]
        )
        board = root / data["board"]
        if not route or not board.is_file():
            raise ValueError("Для маршрута нужны поле и хотя бы одна клетка.")
        for card in cards.values():
            if card.effect not in {"collect", "pass", "extra"} or not card.image.is_file():
                raise ValueError(f"Проверьте эффект и изображение карточки «{card.title}».")
        for space in route:
            if not space.cards or any(key not in cards for key in space.cards):
                raise ValueError(f"Проверьте карточки клетки «{space.label}».")
        if any(cards[key].effect != "collect" for key in route[-1].cards):
            raise ValueError("На финише должны быть обычные карточки.")
        return cls(board, tuple(data["board_size"]), tuple(data["start"]), route, cards)


@dataclass
class Player:
    name: str
    color: str
    position: int = -1
    collected: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Move:
    steps: int
    start: int
    target: int
    card: str


class Game:
    def __init__(self, content, players, rng=None):
        if not 2 <= len(players) <= 4:
            raise ValueError("В партии должно быть от двух до четырёх игроков.")
        self.content = content
        self.players = players
        self.rng = rng if rng is not None else Random()
        self.current = 0
        self.finish_order = []
        self.pending = None
        self.end_reason = None

    @property
    def finish(self):
        return len(self.content.route) - 1

    @property
    def player(self):
        return self.players[self.current]

    def roll(self):
        if self.pending is not None or self.end_reason is not None:
            raise RuntimeError("Сейчас нельзя бросить кость.")
        steps = self.rng.randint(1, 6)
        start = self.player.position
        target = min(start + steps, self.finish)
        card = self.rng.choice(self.content.route[target].cards)
        self.player.position = target
        self.pending = Move(steps, start, target, card)
        return self.pending

    def confirm(self):
        if self.pending is None or self.end_reason is not None:
            raise RuntimeError("Сейчас нельзя завершить ход.")
        move = self.pending
        self.pending = None
        effect = self.content.cards[move.card].effect
        if effect == "collect" and move.card not in self.player.collected:
            self.player.collected.append(move.card)
        if move.target == self.finish:
            self.finish_order.append(self.current)
            if len(self.finish_order) == len(self.players):
                self.end_reason = "Все участники на финише"
                return
        if effect != "extra":
            self.current = (self.current + 1) % len(self.players)
            while self.player.position == self.finish:
                self.current = (self.current + 1) % len(self.players)

    def time_up(self):
        if self.end_reason is None:
            self.end_reason = "Время партии истекло"
