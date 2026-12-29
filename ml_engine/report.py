"""Render a self-contained, read-only explanation report for a local batch."""

from html import escape
from pathlib import Path

from .attribution import DISPLAY

STYLE = """
* {box-sizing:border-box}
body {background:#f1f4f6;color:#172e42;margin:0;font:16px/1.5 system-ui,sans-serif}
main {max-width:980px;background:white;margin:32px auto;padding:4% 5%;border-top:6px solid #0c716d}
header,footer {font:12px/1.6 ui-monospace,monospace;overflow-wrap:anywhere}
header {letter-spacing:.12em;text-transform:uppercase;color:#096461;font-weight:bold}
h1 {font-size:clamp(28px,5vw,42px);line-height:1.15;margin:18px 0}
h2 {margin:36px 0 6px;font-size:22px}
p {max-width:76ch;color:#415669;margin:6px 0 16px}
small,footer {color:#506376}
.score {margin:24px 0;padding:16px 20px;background:#eaf5f4;border-left:4px solid #0c716d}
.score b {font-size:24px}
table {width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}
th,td {border-bottom:1px solid #dde5eb;padding:9px 4px;text-align:right}
th {font-size:12px;color:#506376}
th:first-child,td:first-child {text-align:left}
.track {position:relative;height:12px;background:#edf2f5;border-radius:2px}
.track i {position:absolute;top:0;height:100%;background:#146b84;border-radius:2px}
.track.split::after {content:"";position:absolute;height:18px;top:-3px;left:50%;width:1px;background:#6a7f8c}
.plot {width:30%;padding-left:12px;padding-right:12px}
.up {color:#9f421e}
.track .up {background:#c35a2d}
.down {color:#146b84}
footer {border-top:1px solid #bfcdd4;margin-top:28px;padding-top:16px}
@media(max-width:600px) {main{margin:0;padding:18px}table{font-size:12px}.plot{display:none}}
@media print {main{margin:0;max-width:none;padding:0}body{background:white}tr{break-inside:avoid}
*{print-color-adjust:exact}h2{break-after:avoid}}
"""


def bar(value: float, maximum: float, signed: bool) -> str:
    width = (50 if signed else 100) * abs(value) / (maximum or 1)
    left = (50 - width if value < 0 else 50) if signed else 0
    direction = "up" if signed and value > 0 else "down"
    return (f'<td class="plot" aria-hidden="true"><div class="track {"split" if signed else ""}">'
            f'<i class="{direction}" style="left:{left:.4f}%;width:{width:.4f}%"></i></div></td>')


def narrative(terms: list[dict]) -> str:
    lines = []
    for direction, action in (("higher", "increase"), ("lower", "decrease")):
        group = [t for t in terms if t["direction"] == direction]
        if group:
            term = group[0]
            lines.append(f'The largest {action} came from {DISPLAY[term["feature"]].lower()} '
                         f'({escape(term["display_value"])}).')
    return " ".join(lines) or "All contributions were zero."


def render(path: Path, summary: dict, row: dict) -> None:
    terms = row["terms"]
    local_rows = []
    for term in terms:
        delta = term["shap_log_odds"]
        direction = "up" if delta > 0 else "down" if delta < 0 else ""
        local_rows.append(
            f'<tr><td>{DISPLAY[term["feature"]]}</td><td>{escape(term["display_value"])}</td>'
            f'{bar(delta, abs(terms[0]["shap_log_odds"]), True)}'
            f'<td class="{direction}">{delta:+.4f}</td></tr>'
        )
    cohort = ""
    if summary["rows"] > 1:
        flagged = {t["feature"]: t["mean_abs_shap"] for t in summary["flagged"]}
        overall = summary["all"]
        rows = []
        for item in overall:
            name = item["feature"]
            value = item["mean_abs_shap"]
            subset = f"{flagged[name]:.4f}" if name in flagged else "—"
            rows.append(f'<tr><td>{DISPLAY[name]}</td>{bar(value, overall[0]["mean_abs_shap"], False)}'
                        f'<td>{value:.4f}</td><td>{subset}</td></tr>')
        cohort = f"""
<h2>Which inputs mattered across the batch?</h2>
<p>Mean absolute contribution measures size in either direction. The bars show all
{summary['rows']:,} transactions. The last column covers the {summary['review_candidates']:,}
that crossed the review cutoff.</p>
<table><thead><tr><th>Input</th><th class="plot">Magnitude</th><th>All</th><th>Flagged</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>"""

    status = "Flagged for review" if row["review_candidate"] else "Below review cutoff"
    scope = "Selected event" if summary["rows"] == 1 else (
        "First flagged event" if row["review_candidate"] else "First event")
    html = f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sentinel-X · Transaction explanation</title><style>{STYLE}</style>
<main><header>Sentinel-X &nbsp; / &nbsp; Sparkov · {escape(summary['split'])} · XGBoost</header>
<h1>Why this transaction scored {row['supervised_score']:.2%}</h1>
<small>{scope} · {escape(row['event_id'])} · {escape(row['received_at'])}</small>
<div class="score"><b>{status}</b><br>Model score {row['supervised_score']:.6f}
 &nbsp; / &nbsp; Frozen cutoff {row['cutoff']:.6f}</div>
<p>{narrative(terms)}</p>
<h2>What moved the score?</h2>
<p><strong class="up">Positive values raise</strong> the score.
<strong class="down">Negative values lower</strong> it. Each bar starts at the center.
Contributions add in log odds. They are not percentage points.</p>
<table><thead><tr><th>Input</th><th>Value</th><th class="plot">Lower ← 0 → Higher</th>
<th>Log odds</th></tr></thead><tbody>{''.join(local_rows)}</tbody></table>
<p>Model baseline {row['baseline_log_odds']:.5f} plus all nine contributions gives
{row['margin_log_odds']:.5f} in log odds. The logistic function converts this to the score above.
Displayed values are rounded.</p>
{cohort}
<h2>How to interpret this result</h2>
<p>TreeSHAP uses the fitted trees as its reference. Related inputs can share credit.
These values explain the model's behavior on simulated payments. They cannot establish
intent, prove fraud or authorize an action. The score has not been calibrated for live payments.</p>
<footer>Event scope · {escape(row['tenant_id'])} · Feature version {escape(summary['feature_version'])}<br>
Model SHA-256 · {escape(summary['model_sha256'])}<br>
Feature snapshot SHA-256 · {escape(summary['features_sha256'])}<br>
Maximum score reconstruction error · {summary['max_score_error']:.3g}</footer>
</main></html>"""
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(html + "\n")
