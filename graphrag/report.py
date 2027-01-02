"""A standalone, script-free review sheet with local citation targets."""

from html import escape
from pathlib import Path

from graph_intelligence.report import shared_paths

from .evidence import Scope, authorize_export, money, observations


STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f3f6f7;color:#172f45;font:16px/1.55 system-ui}
main{max-width:980px;margin:auto;padding:3vw}header,section,article{padding:clamp(18px,4vw,38px);
border:1px solid #dbe3e6;border-radius:14px;background:white;margin-bottom:16px}
header{background:#102f46;color:white}header a{color:#8ce8d0}a{color:#075f67}
header small{color:#8ce8d0;letter-spacing:.15em}h1{font-size:clamp(24px,4vw,34px);
line-height:1.18;max-width:38ch}h2{font-size:21px;margin:0 0 10px}p{margin:.65em 0}
article{border-left:5px solid #078679}code{font-size:13px;color:#405c67}
:target{outline:3px solid #da9827;outline-offset:2px}section,article,main{overflow-wrap:anywhere}
section div{overflow:auto}table{border-collapse:collapse;width:100%;text-align:left;
font-size:14px;white-space:nowrap}td,th{padding:10px;border-bottom:1px solid #dbe3e6}
svg{width:100%;text-anchor:middle;font:17px system-ui}.arrow{stroke:#087e80;
stroke-width:2;fill:none;marker-end:url(#tip)}summary{cursor:pointer;color:#075f67}
@media print{body{background:white}header,header small{background:white;color:#172f45}
section,article{break-inside:avoid}table,td code{white-space:normal;font-size:10px}}
"""


def render(path: Path, scope: Scope, result: dict):
    authorize_export(scope, result)
    graph = result["graph"]
    facts = observations(graph, result["hours"])
    peers = graph["other_cards"]
    paths = (shared_paths(graph["card"], peers[0]) if peers else
             f'<h2>Shared merchant paths</h2><p>{escape(facts["overlap"])}</p>')
    recent = "".join(
        f'<li>{escape(p["receipt"])} · {escape(money(p["amount_minor"], graph["currency"]))} '
        f'· <code>{escape(p["event_id"])}</code></li>' for p in graph["recent_card_payments"]
    )
    answers = "".join(
        f'<p>{escape(line["text"])} <a href="#{escape(line["cite"])}">'
        f'[{escape(line["cite"])}]</a></p>' for line in result["answer"]
    )
    notes = "".join(
        f'<article id="{escape(n["id"])}"><b>{escape(n["id"])} · {escape(n["source"])}</b>'
        f'<p>{escape(n["passage"])}</p><small>Published {escape(n["published"])} · '
        f'Rank score {n["score"]:.3f}</small><br><code>SHA-256 {escape(n["revision"])}</code>'
        '</article>' for n in result["guidance"]
    )
    limits = "".join(f"<li>{escape(s)}</li>" for s in result["limitations"])
    html = f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Sentinel-X | Payment evidence</title><style>{STYLE}</style><main>
<header><small>SENTINEL-X &nbsp; / &nbsp; SPARKOV RESEARCH</small>
<h1>{escape(result["question"])}</h1>
<p>{escape(money(graph["amount_minor"], graph["currency"]))} · {escape(graph["receipt_exclusive"])}
<br>Payment {escape(graph["event_id"])}</p></header>
<article><h2>Evidence summary</h2>{answers or "Insufficient evidence for this question."}
<p><small>History · {escape(result["history"])} &nbsp; / &nbsp;
Guidance · {escape(result["guidance_status"])}</small></p></article>
<section id="overlap">{paths}</section>
<section id="merchant"><h2>Merchant history</h2>{escape(facts["merchant"])}
<p><code>{escape(graph["merchant"])}</code></p></section>
<section id="card"><h2>Card history</h2>{escape(facts["card"])}
<p><code>{escape(graph["card"])}</code></p><ul>{recent}</ul></section>
<h2>Retrospective guidance</h2>{notes or "<p>No review note was returned.</p>"}
<section id="timing"><h2>Scope and provenance</h2>{escape(facts["timing"])}
<ul>{limits}</ul>Snapshot through {escape(graph["snapshot_through"])} ·
Retrieved {escape(result["retrieved_at"])}<br>
<code>Sparkov Q1 SHA-256 {escape(graph["source_sha256"])}</code></section>
</main></html>"""
    with path.open("x", encoding="utf-8") as output:
        output.write(html)
