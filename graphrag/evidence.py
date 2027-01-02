"""Scoped, read-only evidence assembly. No arbitrary queries or generated verdicts."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from data_engineering.contract import IDENTIFIER, timestamp, utc_text
from graph_intelligence.context import context
from graph_intelligence.payments import SOURCE, TENANT
from graph_intelligence.store import connect

from .search import REVISION, TOPICS, search, terms


@dataclass(frozen=True)
class Scope:
    """Trusted caller grants one Sparkov anchor and its bounded neighborhood."""

    tenant: str
    event_id: str
    notes: frozenset[str] = TOPICS

    def check(self, tenant: str, event_id: str):
        if tenant != TENANT or self.tenant != tenant or self.event_id != event_id:
            raise PermissionError("outside the authorized payment scope")


def check_snapshot(graph: dict, hours: int):
    start = timestamp(graph["start_inclusive"])
    end = timestamp(graph["receipt_exclusive"])
    if (graph["source_sha256"] != SOURCE or end > timestamp(graph["snapshot_through"])
            or end - start != timedelta(hours=hours)):
        raise ValueError("stale or unexpected snapshot or time range")

    def prior(row, prefix=""):
        if (row[prefix + "event_id"] == graph["event_id"]
                or not start <= timestamp(row[prefix + "receipt"]) < end):
            raise ValueError("payment outside the historical window")

    for row in graph["recent_card_payments"]:
        prior(row)
    for peer in graph["other_cards"]:
        if not peer["examples"] or peer["card"] == graph["card"]:
            raise ValueError("invalid shared-merchant path")
        for row in peer["examples"]:
            prior(row)
            prior(row, "peer_")


def money(minor: int, currency: str) -> str:
    return f"{currency} {minor // 100:,}.{minor % 100:02}"


def observations(graph: dict, hours: int) -> dict:
    history = graph["merchant_history"]
    recent = graph["recent_card_payments"]
    peers = graph["other_cards"]
    currency = graph["currency"]
    facts = {
        "merchant": (
            f"In the preceding {hours} hours this merchant received {history['payments']} "
            f"payments from {history['cards']} distinct cards, totaling "
            f"{money(history['total_minor'], currency)}. "
            f"The selected card accounted for {history['prior_payments_by_card']} payments."
        ),
        "card": "No prior purchases by the selected card were observed in this window.",
        "overlap": "No other card shared a merchant with this card in the observed window.",
        "timing": (f"The window starts at {graph['start_inclusive']} and excludes "
                   f"the reference receipt at {graph['receipt_exclusive']}."),
    }
    if recent:
        latest = recent[0]
        facts["card"] = (f"The last observed purchase by this card in the window was "
                         f"{money(latest['amount_minor'], currency)} at {latest['receipt']}.")
    if peers:
        count = peers[0]["shared_merchants"]
        facts["overlap"] = (f"The closest other card shared {count} distinct "
                            f"merchant{'s' if count != 1 else ''} with this card in the "
                            f"preceding {hours} hours. Shared purchases alone cannot prove fraud.")
    return facts


KEYWORDS = {
    "overlap": "shared common share overlap connection connected same peers other",
    "merchant": "merchant merchants spend total volume store payments",
    "card": "recent latest last purchase purchases activity previous",
    "timing": "window cutoff simultaneous receipt time",
}


def compose(question: str, graph: dict, hours: int, notes: list[dict]) -> list[dict]:
    facts = observations(graph, hours)
    words = terms(question)
    topics = [note["source"].split("#")[1] for note in notes]
    focus = topics[0] if topics else None
    matches = {k: len(words & set(v.split())) for k, v in KEYWORDS.items()}
    best = max(matches, key=matches.get)
    if focus not in facts:
        focus = best if matches[best] else None
    answer = []
    if focus:
        answer.append({"cite": focus, "text": facts[focus]})
    if notes:
        answer.append({"cite": "note-1", "text": notes[0]["passage"]})
    return answer


def retrieve(scope: Scope, event_id: str, question: str, hours: int = 24, *, embed=None) -> dict:
    scope.check(TENANT, event_id)
    question = question.strip()
    if (not IDENTIFIER.fullmatch(event_id) or not 1 <= hours <= 168
            or not question or len(question) > 500):
        raise ValueError("expected a payment ID, 1–168 hours and a short question")
    with connect() as session:
        graph = context(session, event_id, hours, limit=3)
    scope.check(graph["tenant"], graph["event_id"])
    check_snapshot(graph, hours)
    active = {"merchant" if graph["merchant_history"]["payments"] else "coverage"}
    active.add("card" if graph["recent_card_payments"] else "coverage")
    if graph["other_cards"]:
        active.add("overlap")
    notes = search(question, scope.notes, active, embed=embed)
    for i, note in enumerate(notes, start=1):
        note["id"] = f"note-{i}"
    return {
        "scope": "sparkov-research", "question": question, "hours": hours,
        "retrieved_at": utc_text(datetime.now(timezone.utc).replace(microsecond=0)),
        "history": "observed" if active != {"coverage"} else "empty",
        "graph": graph,
        "references": {"merchant": "merchant_history", "card": "recent_card_payments",
                       "overlap": "other_cards", "timing": "receipt_exclusive"},
        "guidance": notes, "guidance_status": (
            "matched" if notes else "no_match" if scope.notes else "disabled"
        ),
        "model_revision": REVISION if scope.notes else None,
        "answer": compose(question, graph, hours, notes),
        "limitations": [
            "Historical simulation. Empty results describe only the observed window.",
            "The lists show at most three payments, three peers and three paths per peer.",
            "Guidance was written after the payments. No fraud verdict is inferred.",
        ],
    }


def authorize_export(scope: Scope, result: dict):
    graph = result["graph"]
    scope.check(graph["tenant"], graph["event_id"])
    if any(n["source"] not in {f"graphrag/guidance.md#{t}" for t in scope.notes}
           for n in result["guidance"]):
        raise PermissionError("guidance access revoked")
    check_snapshot(graph, result["hours"])
