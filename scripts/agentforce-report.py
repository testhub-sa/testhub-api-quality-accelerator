#!/usr/bin/env python3
"""Render `sf agent test run --result-format json` output as an HTML report.

The Agentforce CLI emits json|human|junit|tap but no HTML, and Testing Center's
own view lives inside the org — so a CI run has no shareable artifact. This
turns the CLI's own JSON into one; it invents nothing, every value is read from
the result file.

    python3 scripts/agentforce-report.py <test-result.json> <out.html>
"""
import html
import json
import sys


def main(src: str, dest: str) -> None:
    with open(src) as fh:
        data = json.load(fh)
    cases = data.get('testCases', [])
    passed = sum(1 for c in cases if all(r['result'] == 'PASS' for r in c['testResults']))
    rows = []
    for c in cases:
        gen = c.get('generatedData', {})
        checks = ''.join(
            f"<tr><td>{html.escape(r['name'])}</td>"
            f"<td>{html.escape(str(r['expectedValue']))}</td>"
            f"<td>{html.escape(str(r['actualValue']))}</td>"
            f"<td class='{'ok' if r['result'] == 'PASS' else 'bad'}'>{r['result']}</td></tr>"
            for r in c['testResults'])
        rows.append(
            f"<h3>#{c['testNumber']} — {html.escape(c['inputs']['utterance'])}</h3>"
            f"<p class=resp>{html.escape(html.unescape(str(gen.get('generatedResponse', ''))))}</p>"
            f"<table><tr><th>Assertion</th><th>Expected</th><th>Actual</th><th></th></tr>{checks}</table>")

    verdict = 'ALL CASES PASSED' if passed == len(cases) else f'{passed}/{len(cases)} CASES FULLY PASSED'
    out = f"""<!doctype html><html><head><meta charset="utf-8">
<title>Agentforce test report — {html.escape(data.get('subjectName', ''))}</title><style>
body{{margin:0;padding:40px 24px;background:#0E0E0F;color:#F4F4F5;font:14px/1.55 -apple-system,'Segoe UI',sans-serif}}
.wrap{{max-width:820px;margin:0 auto}} h1{{font-size:21px;margin:0 0 4px}}
.sub{{color:#86868E;margin:0 0 22px}} h3{{font-size:14px;margin:26px 0 6px}}
.verdict{{display:inline-block;padding:6px 14px;border-radius:8px;font-weight:600;margin-bottom:20px;
background:{'#123B26' if passed == len(cases) else '#3B2A12'};color:{'#36D07A' if passed == len(cases) else '#FFB224'}}}
table{{width:100%;border-collapse:collapse;margin-bottom:10px}}
th,td{{text-align:left;padding:7px 9px;border-bottom:1px solid #26262B;font-size:12.5px;vertical-align:top}}
th{{color:#86868E}} .ok{{color:#36D07A;font-weight:600}} .bad{{color:#F87171;font-weight:600}}
.resp{{color:#B5B5BA;font-style:italic;margin:0 0 8px;font-size:13px}}
</style></head><body><div class=wrap>
<h1>Agentforce Test Report</h1>
<p class=sub>Agent <strong>{html.escape(data.get('subjectName', ''))}</strong> · status {html.escape(data.get('status', ''))} ·
{html.escape(data.get('startTime', ''))} → {html.escape(data.get('endTime', ''))} ·
rendered by TestHub Automation Studio from the Salesforce CLI's own JSON results</p>
<span class=verdict>{verdict}</span>
{''.join(rows)}
</div></body></html>"""
    with open(dest, 'w') as fh:
        fh.write(out)
    print(f'{dest}  ({passed}/{len(cases)} cases fully passed)')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
