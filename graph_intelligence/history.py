"""Compute point-in-time graph counts over the incoming edges of each merchant."""

from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from itertools import groupby
from operator import attrgetter
from typing import Iterable, Iterator

from .payments import Payment

GRAPH_FEATURES = (
    "merchant_payments_1h", "merchant_cards_1h", "merchant_payments_24h",
    "merchant_cards_24h", "merchant_total_minor_24h", "card_merchant_payments_24h",
)


@dataclass
class Incoming:
    edges: deque[Payment] = field(default_factory=deque)
    cards: Counter[str] = field(default_factory=Counter)
    total: int = 0

    def expire(self, start: int) -> None:
        while self.edges and self.edges[0].received_at < start:
            edge = self.edges.popleft()
            self.total -= edge.amount_minor
            self.cards[edge.card] -= 1
            if not self.cards[edge.card]:
                del self.cards[edge.card]

    def add(self, edge: Payment) -> None:
        self.edges.append(edge)
        self.cards[edge.card] += 1
        self.total += edge.amount_minor


def features(edges: Iterable[Payment]) -> Iterator[tuple[Payment, dict[str, int]]]:
    """Use [receipt - window, receipt). Simultaneous payments never see each other."""
    histories = defaultdict(lambda: (Incoming(), Incoming()))
    previous = None
    for now, group in groupby(edges, attrgetter("received_at")):
        if previous is not None and now < previous:
            raise ValueError("payments must be ordered by receipt time")
        previous = now
        pending = []
        for edge in group:
            hour, day = histories[edge.tenant, edge.currency, edge.merchant]
            hour.expire(now - 3600)
            day.expire(now - 86400)
            values = (len(hour.edges), len(hour.cards), len(day.edges), len(day.cards),
                      day.total, day.cards[edge.card])
            yield edge, dict(zip(GRAPH_FEATURES, values, strict=True))
            pending.append((edge, hour, day))
        for edge, hour, day in pending:
            hour.add(edge)
            day.add(edge)
