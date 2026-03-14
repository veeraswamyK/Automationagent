
import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Dict, Any


class AllureReporter:

    def generate(self, results_dir: Path, report_dir: Path) -> Path:
       
        report_dir.mkdir(parents=True, exist_ok=True)
        allure_cli = shutil.which("allure")
        if allure_cli:
            try:
                subprocess.run(
                    [allure_cli, "generate", str(results_dir),
                     "-o", str(report_dir), "--clean"],
                    check=True,
                    capture_output=True,
                )
                index = report_dir / "index.html"
                if index.exists():
                    print(f"Allure CLI report: {index}")
                    return index
            except subprocess.CalledProcessError as e:
                print(f"Allure CLI failed: {e} — using built-in reporter")

        # Built-in fallback HTML report
        return self._build_html_report(results_dir, report_dir)

    # ── Built-in HTML Report ──────────────────────────────────────────────

    def _build_html_report(self, results_dir: Path, report_dir: Path) -> Path:
        test_results = self._load_allure_results(results_dir)
        html = self._render_html(test_results)
        output = report_dir / "allure_report.html"
        output.write_text(html, encoding="utf-8")
        print(f"Built-in HTML report: {output}")
        return output

    def _load_allure_results(self, results_dir: Path):
        results = []
        for f in sorted(results_dir.glob("*-result.json")):
            try:
                data = json.loads(f.read_text())
                status_map = {"passed": "PASS", "failed": "FAIL",
                              "broken": "FAIL", "skipped": "SKIP"}
                results.append({
                    "name": data.get("name", f.stem),
                    "status": status_map.get(data.get("status", ""), "UNKNOWN"),
                    "duration_ms": data.get("stop", 0) - data.get("start", 0),
                    "error": (data.get("statusDetails") or {}).get("message", ""),
                    "labels": {
                        lbl["name"]: lbl["value"]
                        for lbl in data.get("labels", [])
                    },
                    "steps": [
                        {"name": s.get("name", ""), "status": s.get("status", "")}
                        for s in data.get("steps", [])
                    ],
                })
            except Exception:
                continue
        return results

    def _render_html(self, results) -> str:
        passed  = sum(1 for r in results if r["status"] == "PASS")
        failed  = sum(1 for r in results if r["status"] == "FAIL")
        skipped = sum(1 for r in results if r["status"] == "SKIP")
        total   = len(results)
        pass_pct = round(passed / total * 100, 1) if total else 0

        rows = ""
        for r in results:
            badge_color = {"PASS":"#2ecc71", "FAIL":"#e74c3c", "SKIP": "#f39c12"}.get(r["status"], "#95a5a6")
            dur = f"{r['duration_ms'] / 1000:.2f}s" if r["duration_ms"] else "—"
            feature = r["labels"].get("feature", "—")
            severity = r["labels"].get("severity", "—")
            error_html = f'<small style="color:#c0392b">{r["error"][:200]}</small>' if r["error"] else ""
            rows += f"""
<tr>
  <td>{r["name"]}</td>
  <td><span style="background:{badge_color};color:#fff;padding:2px 8px;border-radius:12px;font-size:12px">{r["status"]}</span></td>
  <td>{feature}</td>
  <td>{severity}</td>
  <td>{dur}</td>
  <td>{error_html}</td>
</tr>"""

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Allure Test Report</title>
<style>
  *, *::before, *::after {{ box-sizing: border-box; }}
  body {{ font-family: 'Segoe UI', Arial, sans-serif; margin: 0; background: #f4f6fb; color: #2c3e50; }}
  header {{ background: linear-gradient(135deg, #1a3a6b 0%, #2980b9 100%);
            color: #fff; padding: 28px 40px; }}
  header h1 {{ margin: 0 0 4px; font-size: 28px; }}
  header p  {{ margin: 0; opacity: .8; font-size: 14px; }}
  .cards   {{ display: flex; gap: 16px; padding: 24px 40px; flex-wrap: wrap; }}
  .card    {{ flex: 1; min-width: 140px; background: #fff; border-radius: 10px;
              padding: 20px 24px; box-shadow: 0 2px 8px rgba(0,0,0,.08); text-align: center; }}
  .card .num {{ font-size: 36px; font-weight: 700; }}
  .card .lbl {{ font-size: 13px; color: #7f8c8d; margin-top: 4px; }}
  .pass  {{ color: #2ecc71; }} .fail {{ color: #e74c3c; }}
  .skip  {{ color: #f39c12; }} .total{{ color: #2980b9; }}
  .prog-wrap{{ padding: 0 40px 10px; }}
  .prog-bar {{ height: 12px; background: #ecf0f1; border-radius: 6px; overflow: hidden; }}
  .prog-fill{{ height: 100%; background: linear-gradient(90deg,#2ecc71,#27ae60);
               width: {pass_pct}%; transition: width .4s; }}
  .prog-lbl {{ font-size: 13px; color: #7f8c8d; margin-top: 6px; }}
  table  {{ width: calc(100% - 80px); margin: 0 40px 40px;
            border-collapse: collapse; background: #fff;
            border-radius: 10px; overflow: hidden;
            box-shadow: 0 2px 8px rgba(0,0,0,.08); }}
  th     {{ background: #1a3a6b; color: #fff; padding: 12px 14px;
            font-size: 13px; text-align: left; }}
  td     {{ padding: 11px 14px; font-size: 13px;
            border-bottom: 1px solid #ecf0f1; vertical-align: top; }}
  tr:last-child td {{ border-bottom: none; }}
  tr:hover td {{ background: #f0f7ff; }}
  footer {{ text-align: center; color: #95a5a6; font-size: 12px; padding: 16px; }}
</style>
</head>
<body>
<header>
  <h1>Allure Test Execution Report</h1>
  <p>Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")} &nbsp;|&nbsp; AI-Powered Test Automation Agent</p>
</header>

<div class="cards">
  <div class="card"><div class="num total">{total}</div><div class="lbl">Total</div></div>
  <div class="card"><div class="num pass">{passed}</div><div class="lbl">Passed</div></div>
  <div class="card"><div class="num fail">{failed}</div><div class="lbl">Failed</div></div>
  <div class="card"><div class="num skip">{skipped}</div><div class="lbl">Skipped</div></div>
  <div class="card"><div class="num total">{pass_pct}%</div><div class="lbl">Pass Rate</div></div>
</div>

<div class="prog-wrap">
  <div class="prog-bar"><div class="prog-fill"></div></div>
  <div class="prog-lbl">{passed} of {total} tests passed ({pass_pct}%)</div>
</div>

<table>
  <thead>
    <tr>
      <th>Test Name</th><th>Status</th><th>Feature</th>
      <th>Severity</th><th>Duration</th><th>Error</th>
    </tr>
  </thead>
  <tbody>{rows if rows else '<tr><td colspan="6" style="text-align:center;color:#95a5a6">No test results found</td></tr>'}</tbody>
</table>

<footer>Manual-to-Automation Engineering Agent &mdash; Allure Report</footer>
</body>
</html>"""
