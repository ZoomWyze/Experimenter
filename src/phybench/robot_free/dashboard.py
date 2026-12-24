#!/usr/bin/env python3
"""Build a compact self-contained dashboard for a robot-free run."""

from __future__ import annotations

import html
import json
import sys
from pathlib import Path


def build_dashboard(run_dir: Path) -> Path:
    run_dir = Path(run_dir).resolve()
    result = json.loads((run_dir / "result.json").read_text(encoding="utf-8"))
    full = json.loads((run_dir / "full_result.json").read_text(encoding="utf-8"))
    transcript = full.get("transcript", [])
    frames = sorted((run_dir / "frames").glob("*.svg"))
    cards = []
    for row in transcript:
        title = f"#{row.get('sequence')} {row.get('type')} · {row.get('name')}"
        cards.append(
            '<details><summary>' + html.escape(title) + '</summary><pre>'
            + html.escape(json.dumps(row, indent=2, ensure_ascii=False))
            + "</pre></details>"
        )
    gallery = "".join(
        f'<figure><img src="frames/{html.escape(path.name)}"><figcaption>{html.escape(path.stem)}</figcaption></figure>'
        for path in frames
    )
    video = ""
    is_result_only = result.get("evaluation_protocol") == "scientific-result-only-v1"
    is_outcome = is_result_only or result.get("evaluation_protocol") == "scientific-outcome-v1"
    checks = result.get("outcome", {}).get("checks", result.get("hard_gates", []))
    if is_outcome:
        checks = checks + result.get("outcome", {}).get("evidence_checks", [])
    failed_gates = [g for g in checks if not g.get("passed")]
    failures = "".join(
        "<li><strong>" + html.escape(str(g.get("id", ""))) + "</strong>: "
        + html.escape(str(g.get("detail") or g.get("name", ""))) + "</li>"
        for g in failed_gates)
    termination = result.get("termination_reason") or full.get("termination_reason")
    explanation = ("<p>Stopped: " + html.escape(str(termination)) + "</p>") if termination else ""
    if failed_gates:
        explanation += ("<p>Final scientific correctness, submission validity and budget compliance determine success.</p>" if is_result_only else "<p>Scientific correctness and evidence sufficiency are independent required conditions.</p>" if is_outcome
                        else "<p>The overall score does not override these required checks.</p>") + "<ul>" + failures + "</ul>"
    if is_outcome:
        outcome = result.get("outcome", {})
        explanation += "<p>Scientific result correct: " + str(outcome.get("scientific_result_correct") is True) + "; evidence sufficient: " + ("not assessed" if is_result_only else str(outcome.get("evidence_sufficient") is True)) + ".</p>"
    if (run_dir / "isaac-overview.mp4").is_file():
        video = '''<h2>Isaac Sim 3D replay</h2>
<video controls preload="metadata" src="isaac-overview.mp4"></video>
<p>The video replays this exact tool transcript without a robot.</p>'''
    page = f'''<!doctype html><html><head><meta charset="utf-8"><title>{html.escape(result['task'])}</title>
<style>body{{margin:0;background:#07101d;color:#dce8ff;font:15px system-ui}}main{{max-width:1220px;margin:auto;padding:28px}}h1{{margin-bottom:4px}}.badge{{display:inline-block;padding:5px 9px;border-radius:999px;background:#14345a;margin-right:8px}}pre{{white-space:pre-wrap;background:#0b1728;padding:14px;border-radius:10px;overflow:auto}}details{{background:#0d1b2e;margin:8px 0;padding:10px 14px;border:1px solid #203a5d;border-radius:10px}}.gallery{{display:grid;grid-template-columns:repeat(auto-fit,minmax(360px,1fr));gap:14px}}figure{{margin:0;background:#0d1b2e;padding:10px;border-radius:12px}}img,video{{width:100%;background:#09111f;border-radius:12px}}figcaption{{padding:6px}}</style></head><body><main>
<h1>{html.escape(result['task'])}</h1><p><span class="badge">robot-free</span><span class="badge">{'PASS' if result.get('passed') else 'FAIL'}</span><span class="badge">seed {result.get('seed')}</span></p>
{explanation}
<h2>Result</h2><pre>{html.escape(json.dumps(result, indent=2, ensure_ascii=False))}</pre>
{video}
<h2>Visual observations</h2><div class="gallery">{gallery or '<p>No visual observations.</p>'}</div>
<h2>Tool trajectory</h2>{''.join(cards)}
</main></body></html>'''
    output = run_dir / "dashboard.html"
    output.write_text(page, encoding="utf-8")
    return output


def main() -> int:
    print(build_dashboard(Path(sys.argv[1])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
