"""Rebuildable, resumable Neo4j projection for the pinned Sparkov snapshot."""

import os
from contextlib import contextmanager
from dataclasses import asdict
from typing import Iterator

from neo4j import GraphDatabase, Session

from .payments import SOURCE, TENANT, TOTAL, Payment, snapshot

CONSTRAINTS = (
    "CREATE CONSTRAINT sx_card IF NOT EXISTS FOR (c:SXCard) REQUIRE (c.tenant, c.id) IS UNIQUE",
    "CREATE CONSTRAINT sx_merchant IF NOT EXISTS FOR (m:SXMerchant) REQUIRE (m.tenant, m.id) IS UNIQUE",
    "CREATE CONSTRAINT sx_payment IF NOT EXISTS FOR ()-[p:SX_PAID]-() "
    "REQUIRE (p.tenant, p.event_id) IS UNIQUE",
    "CREATE CONSTRAINT sx_projection IF NOT EXISTS FOR (s:SXProjection) REQUIRE s.tenant IS UNIQUE",
)

WRITE = """
UNWIND $rows AS row
MERGE (c:SXCard {tenant:row.tenant, id:row.card})
MERGE (m:SXMerchant {tenant:row.tenant, id:row.merchant})
MERGE (c)-[p:SX_PAID {tenant:row.tenant, event_id:row.event_id}]->(m)
ON CREATE SET p.received_at=row.received_at, p.event_time=row.event_time,
              p.amount_minor=row.amount_minor, p.currency=row.currency
WITH p, row
WHERE p.received_at=row.received_at AND p.event_time=row.event_time
  AND p.amount_minor=row.amount_minor AND p.currency=row.currency
RETURN count(*) AS written
"""

READ = """
MATCH (c:SXCard)-[p:SX_PAID {tenant:$tenant}]->(m:SXMerchant)
RETURN p.tenant, p.event_id, c.id, m.id, p.event_time, p.received_at, p.amount_minor,
       p.currency, c.tenant, m.tenant, size(keys(p))
"""


@contextmanager
def connect() -> Iterator[Session]:
    keys = ("NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD", "NEO4J_DATABASE")
    if not all(os.environ.get(k) for k in keys):
        raise ValueError("set all four Neo4j environment variables")
    uri, user, password, database = (os.environ[k] for k in keys)
    with GraphDatabase.driver(uri, auth=(user, password), connection_timeout=10) as driver:
        with driver.session(database=database) as session:
            yield session


def state(session: Session) -> dict:
    record = session.run(
        "MATCH (s:SXProjection {tenant:$tenant}) RETURN properties(s) AS state",
        tenant=TENANT,
    ).single()
    if not record or record["state"]["source"] != SOURCE:
        raise ValueError("missing or mismatched graph snapshot")
    return record["state"]


def ready(session: Session) -> dict:
    meta = state(session)
    if not meta["complete"] or meta["applied"] != TOTAL:
        raise ValueError("incomplete projection, resume import before querying")
    return meta


def write_batch(tx, rows: list[dict], offset: int) -> None:
    # Acquire a write lock on the checkpoint before inspecting its offset.
    current = tx.run(
        "MATCH (s:SXProjection {tenant:$tenant, source:$source}) "
        "SET s.applied=s.applied+0 RETURN s.applied AS n, s.complete AS complete",
        tenant=TENANT, source=SOURCE,
    ).single(strict=True)
    if current["complete"] or current["n"] != offset:
        raise ValueError("projection advanced, resume from the committed checkpoint")
    n = tx.run(WRITE, rows=rows).single(strict=True)["written"]
    if n != len(rows):
        raise ValueError("conflicting payment attributes")
    tx.run(
        "MATCH (s:SXProjection {tenant:$tenant}) "
        "SET s.applied=$position, s.last_receipt=$receipt, s.last_event=$event",
        tenant=TENANT, position=offset + n, receipt=rows[-1]["received_at"],
        event=rows[-1]["event_id"],
    ).consume()


def verify(session: Session, payments: list[Payment]) -> dict:
    """Match every stored endpoint and payment property against the pinned input."""
    expected = {p.event_id: p for p in payments}
    cards = {p.card for p in payments}
    merchants = {p.merchant for p in payments}
    for record in session.run(READ, tenant=TENANT):
        *values, card_tenant, merchant_tenant, property_count = record.values()
        payment = Payment(*values)
        if (card_tenant != TENANT or merchant_tenant != TENANT or property_count != 6
                or payment != expected.pop(payment.event_id, None)):
            raise ValueError("unexpected or inconsistent graph payment")
    counts = session.run(
        "CALL () { MATCH (c:SXCard {tenant:$tenant}) RETURN count(c) AS cards } "
        "CALL () { MATCH (m:SXMerchant {tenant:$tenant}) RETURN count(m) AS merchants } "
        "CALL () { MATCH ()-[p:SX_PAID {tenant:$tenant}]->() RETURN count(p) AS payments } "
        "RETURN cards, merchants, payments", tenant=TENANT,
    ).single(strict=True).data()
    if expected or counts != dict(cards=len(cards), merchants=len(merchants), payments=len(payments)):
        raise ValueError("incomplete or extraneous graph data")
    return counts


def project(session: Session, batch_size: int = 2000) -> dict:
    if not 1 <= batch_size <= 10000:
        raise ValueError("batch size must be between 1 and 10000")
    payments = snapshot()
    for constraint in CONSTRAINTS:
        session.run(constraint).consume()
    session.run("CALL db.awaitIndexes(120)").consume()
    session.run(
        "MERGE (s:SXProjection {tenant:$tenant}) "
        "ON CREATE SET s.applied=0, s.source=$source, s.complete=false",
        tenant=TENANT, source=SOURCE,
    ).consume()
    offset = state(session)["applied"]
    if not 0 <= offset <= len(payments):
        raise ValueError("invalid checkpoint")
    for i in range(offset, len(payments), batch_size):
        rows = [asdict(p) for p in payments[i:i + batch_size]]
        session.execute_write(write_batch, rows, i)
    counts = verify(session, payments)
    session.run(
        "MATCH (s:SXProjection {tenant:$tenant, source:$source, applied:$n}) "
        "SET s.complete=true RETURN s.applied",
        tenant=TENANT, source=SOURCE, n=TOTAL,
    ).single(strict=True)
    return {**counts, "new_rows": len(payments) - offset, "checkpoint": ready(session)}
