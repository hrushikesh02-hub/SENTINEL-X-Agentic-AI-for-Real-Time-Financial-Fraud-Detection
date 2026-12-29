"""Bounded, historical card and merchant neighborhoods around one payment."""

from datetime import datetime, timezone

from neo4j import Query, Session

from data_engineering.contract import IDENTIFIER, utc_text
from .payments import TENANT
from .store import ready

ANCHOR = """
MATCH (c:SXCard {tenant:$tenant})-[p:SX_PAID {tenant:$tenant,event_id:$event}]->
      (m:SXMerchant {tenant:$tenant})
RETURN c.id AS card, m.id AS merchant, p.received_at AS receipt, p.currency AS currency,
       p.amount_minor AS amount_minor
"""

MERCHANT = """
MATCH (c:SXCard {tenant:$tenant})-[p:SX_PAID {tenant:$tenant,currency:$currency}]->
      (m:SXMerchant {tenant:$tenant,id:$merchant})
WHERE $start <= p.received_at < $end
RETURN count(p) AS payments, count(DISTINCT c) AS cards, coalesce(sum(p.amount_minor),0) AS total_minor,
       count(CASE WHEN c.id=$card THEN 1 END) AS prior_payments_by_card
"""

CARD = """
MATCH (c:SXCard {tenant:$tenant,id:$card})-[p:SX_PAID {tenant:$tenant,currency:$currency}]->
      (m:SXMerchant {tenant:$tenant})
WHERE $start <= p.received_at < $end
RETURN p.event_id AS event_id, m.id AS merchant, p.received_at AS receipt,
       p.amount_minor AS amount_minor
ORDER BY receipt DESC, event_id LIMIT $limit
"""

# Collapse repeat payments to a single witness before expanding to another card.
PEERS = """
MATCH (c:SXCard {tenant:$tenant,id:$card})-[a:SX_PAID {tenant:$tenant,currency:$currency}]->
      (m:SXMerchant {tenant:$tenant})
WHERE $start <= a.received_at < $end
WITH c, m, min([a.received_at, a.event_id]) AS first
MATCH (m)<-[b:SX_PAID {tenant:$tenant,currency:$currency}]-(other:SXCard {tenant:$tenant})
WHERE other <> c AND $start <= b.received_at < $end
WITH other, m, first, min([b.received_at, b.event_id]) AS second
WITH other, m, first, second ORDER BY m.id
RETURN other.id AS card, count(*) AS shared_merchants,
       collect({merchant:m.id, event_id:first[1], peer_event_id:second[1],
                receipt:first[0], peer_receipt:second[0]})[..3] AS examples
ORDER BY shared_merchants DESC, card LIMIT $limit
"""


def iso(seconds: int) -> str:
    return utc_text(datetime.fromtimestamp(seconds, tz=timezone.utc))


def context(session: Session, event_id: str, hours: int = 24, limit: int = 10) -> dict:
    if not IDENTIFIER.fullmatch(event_id) or not 1 <= hours <= 168 or not 1 <= limit <= 50:
        raise ValueError("expected an event ID, 1–168 hours and 1–50 results")
    meta = ready(session)
    anchor = session.run(Query(ANCHOR, timeout=15), tenant=TENANT, event=event_id).single()
    if not anchor:
        raise ValueError("event missing from the Sparkov graph")
    end = anchor["receipt"]
    if end > meta["last_receipt"]:
        raise ValueError("payment is beyond the projection watermark")
    params = dict(tenant=TENANT, card=anchor["card"], merchant=anchor["merchant"],
                  start=end - hours * 3600, end=end, currency=anchor["currency"], limit=limit)
    merchant = session.run(Query(MERCHANT, timeout=15), params).single(strict=True).data()
    recent = session.run(Query(CARD, timeout=15), params).data()
    peers = session.run(Query(PEERS, timeout=15), params).data()
    for row in recent:
        row["receipt"] = iso(row["receipt"])
    for peer in peers:
        for path in peer["examples"]:
            for key in ("receipt", "peer_receipt"):
                path[key] = iso(path[key])
    return {
        "source_sha256": meta["source"], "snapshot_through": iso(meta["last_receipt"]),
        "tenant": TENANT, "event_id": event_id, "card": anchor["card"],
        "merchant": anchor["merchant"], "currency": anchor["currency"],
        "amount_minor": anchor["amount_minor"], "start_inclusive": iso(params["start"]),
        "receipt_exclusive": iso(end), "limit": limit,
        "merchant_history": merchant, "recent_card_payments": recent, "other_cards": peers,
        "interpretation": "Shared merchants are ambiguous. These paths show purchases, "
                          "not direct transfers, shared ownership or proof of fraud.",
    }
