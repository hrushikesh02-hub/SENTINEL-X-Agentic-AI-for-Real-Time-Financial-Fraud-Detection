"""Render one local graph query as a static, self-contained evidence sheet."""

from html import escape
from pathlib import Path


def short(identifier: str) -> str:
    return escape(identifier.split("-")[-1][:8])


def shared_paths(card: str, peer: dict) -> str:
    paths = peer["examples"]
    height = 100 * len(paths) + 40
    middle = height // 2
    nodes, rows = [], []
    for index, path in enumerate(paths):
        y = 70 + index * 100
        name = short(path["merchant"])
        nodes.append(f"""
        <path d="M190 {middle} L344 {y}" class="arrow"/>
        <path d="M710 {middle} L556 {y}" class="arrow"/>
        <rect x="350" y="{y-24}" width="200" height="48" rx="8" fill="#d4eeec"/>
        <text x="450" y="{y+6}" fill="#124d50">Merchant {name}</text>""")
        rows.append(f"""<tr><td>{name}</td><td>{escape(path["receipt"])}<br>
        <code>{escape(path["event_id"])}</code></td><td>{escape(path["peer_receipt"])}<br>
        <code>{escape(path["peer_event_id"])}</code></td></tr>""")
    return f"""
    <h2>Shared merchant paths</h2>
    <p>The highest-ranked other card visited <b>{peer['shared_merchants']}</b> of the same merchants.
    Showing {len(paths)} examples. Arrows point from each paying card to its merchant.</p>
    <svg viewBox="0 0 900 {height}" role="img" aria-label="Two cards paying shared merchants">
    <defs><marker id="tip" markerWidth="6" markerHeight="6" refX="5" refY="3"
    orient="auto"><path d="M0 0 L6 3 L0 6Z" fill="#087e80"/></marker></defs>
    {''.join(nodes)}
    <rect x="10" y="{middle-30}" width="180" height="60" rx="8" fill="#153552"/>
    <rect x="710" y="{middle-30}" width="180" height="60" rx="8" fill="#153552"/>
    <text x="100" y="{middle+6}" fill="white">Card {short(card)}</text>
    <text x="800" y="{middle+6}" fill="white">Card {short(peer['card'])}</text>
    </svg>
    <h2>Source payments</h2>
    <p>Each example links the earliest matching payment for each card in the window.
    Entity aliases are shortened for display. Full transaction IDs appear below.</p>
    <div><table><thead><tr><th>Merchant</th><th>Selected card</th><th>Other card</th></tr></thead>
    <tbody>{''.join(rows)}</tbody></table></div>"""


def render(path: Path, result: dict) -> None:
    history = result["merchant_history"]
    peers = result["other_cards"]
    content = (shared_paths(result["card"], peers[0]) if peers else
               "<h2>Shared merchant paths</h2><p>No shared merchants in this window.</p>")
    amount = result["amount_minor"]
    html = f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sentinel-X · Payment graph</title>
<style>
body{{background:#eff4f6;color:#173550;font:16px/1.55 system-ui,sans-serif;margin:0}}
main{{max-width:960px;background:white;margin:24px auto;padding:4%;border-top:6px solid #087e80}}
h1{{font-size:clamp(26px,4vw,40px);margin:12px 0 4px;line-height:1.2}}
h2{{font-size:21px;margin:28px 0 0}}p{{margin:6px 0 14px;color:#42586a}}
header,footer{{color:#086c6c;font:13px/1.6 monospace;overflow-wrap:anywhere}}
aside{{padding:16px 22px;background:#eef7f6;border-left:4px solid #087e80;margin:24px 0}}
svg{{display:block;background:#f7fafb;width:100%;border-radius:10px}}
text{{font:bold 16px system-ui,sans-serif;text-anchor:middle}}
.arrow{{stroke:#087e80;stroke-width:2;fill:none;marker-end:url(#tip)}}
div{{overflow:auto}}table{{width:100%;text-align:left;font-size:14px;border-collapse:collapse}}
td,th{{padding:10px 6px;border-bottom:1px solid #dbe6e9}}code{{font-size:12px}}
footer{{margin-top:24px}}@media print{{main{{margin:0;padding:0}}}}
</style><main>
<header>SENTINEL-X &nbsp; / &nbsp; GRAPH INTELLIGENCE &nbsp; / &nbsp; SPARKOV</header>
<h1>Payment history before a ${amount//100:,}.{amount%100:02d} purchase</h1>
<p>From {escape(result['start_inclusive'])} up to, excluding, {escape(result['receipt_exclusive'])}.</p>
<aside>Merchant <b>{short(result['merchant'])}</b> received <b>{history['payments']}</b> earlier
payments from <b>{history['cards']}</b> distinct cards. The selected card made
<b>{history['prior_payments_by_card']}</b> of those payments.</aside>
{content}
<aside>{escape(result['interpretation'])}</aside>
<footer>Source event · {escape(result['event_id'])}<br>
Projection through · {escape(result['snapshot_through'])}<br>
Input SHA-256 · {escape(result['source_sha256'])}</footer></main></html>"""
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(html + "\n")
