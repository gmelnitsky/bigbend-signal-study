"""Generate the local review page from the current report tables."""
import html
import json

from common import BUILD, ROOT
from report_tables import study_comparison

REP = BUILD / "report"


def md_to_html(md):
    out, rows = [], []
    def flush():
        if rows:
            head, body = rows[0], rows[2:]
            out.append("<table><thead><tr>" + "".join(f"<th>{html.escape(c)}</th>" for c in head) + "</tr></thead><tbody>"
                       + "".join("<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in r) + "</tr>" for r in body)
                       + "</tbody></table>")
            rows.clear()
    for line in md.splitlines():
        if line.startswith("|"):
            rows.append([c.strip() for c in line.strip("|").split("|")])
        else:
            flush()
            if line.startswith("## "):
                out.append(f"<h3>{html.escape(line[3:])}</h3>")
            elif line.strip() and not line.startswith("# "):
                out.append(f"<p>{html.escape(line)}</p>")
    flush()
    return "\n".join(out)


def section(title, source, opened=False):
    table = md_to_html((REP / source).read_text(encoding="utf-8"))
    return f"<details {'open' if opened else ''}><summary>{title}</summary><div>{table}</div></details>"


def main():
    comparison = json.loads((BUILD / "study1/evaluation.json").read_text(encoding="utf-8"))
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Big Bend Project Review</title>
<style>
body{{font:16px/1.5 system-ui,sans-serif;max-width:1050px;margin:24px auto;padding:0 16px;color:#161616}}
table{{border-collapse:collapse;width:100%;font-size:14px;margin:8px 0}}
th,td{{border-bottom:1px solid #ddd;padding:5px 7px;text-align:left;vertical-align:top}}
details{{border:1px solid #ddd;border-radius:6px;margin:12px 0;padding:12px}}
summary{{cursor:pointer;font-weight:650}} details>div{{overflow-x:auto}}
img{{height:auto;max-width:100%}} p{{max-width:76ch}} .figs{{display:grid;grid-template-columns:repeat(auto-fit,minmax(265px,1fr));gap:12px}}
</style></head><body>
<h1>Big Bend data and simulation review</h1>
<p>Composite weekday 5–6 p.m. scenario · {len(comparison['pairs'])} paired held-out draws</p>
<p>{study_comparison(comparison)}</p>
<p><a href="build/run_manifest.json">Run settings, seeds and hashes</a> · <a href="build/site/held-out-runs.csv">Held-out runs and stop-line counts</a> · <a href="build/site/index.html">Project site</a></p>
<img src="build/report/results.png" alt="Held-out SUMO delay by plan">
{section("Plan comparison and congestion", "results.md", True)}
{section("Stop-line volume fit", "validation.md")}
{section("Turning counts and lanes", "volumes.md")}
{section("County timing sheets", "timing.md")}
{section("Input provenance", "provenance.md")}
{section("Training and held-out comparison", "study1.md")}
<div class="figs"><img src="build/study1/prediction.png" alt="Formula prediction">
<img src="build/study1/convergence.png" alt="Simulator search convergence"></div>
<img src="build/report/time-space.png" alt="Northbound and southbound through-green windows by plan">
</body></html>
"""
    (ROOT / "REVIEW.html").write_text(page, encoding="utf-8")


if __name__ == "__main__":
    main()
