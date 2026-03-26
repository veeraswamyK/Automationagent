
import smtplib
import ssl
import os
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Union

from config.settings import Settings


class EmailNotifier:
    
    def __init__(self, settings: Settings):
        self.settings = settings

    def send(
        self,
        recipients: Union[str, List[str]],
        results: Dict[str, Any],
        app_url: str,
        excel_path: Path,
        report_path: Path,
        timestamp: str,
    ):
        """Build and send the notification email."""
        if not self.settings.smtp_user or not self.settings.smtp_password:
            print("SMTP credentials not set — skipping email")
            return

        if isinstance(recipients, str):
            recipients = [r.strip() for r in recipients.split(",") if r.strip()]

        msg = MIMEMultipart("related")
        msg["Subject"] = self._subject(results, app_url)
        msg["From"]    = self.settings.email_from or self.settings.smtp_user
        msg["To"]      = ", ".join(recipients)

        # Attach HTML body
        html_body = self._build_html(results, app_url, timestamp)
        msg.attach(MIMEText(html_body, "html", "utf-8"))

        # Attach Excel file
        if excel_path and excel_path.exists():
            self._attach_file(msg, excel_path, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

        # Attach HTML report
        if report_path and report_path.exists():
            self._attach_file(msg, report_path, "text/html")

        # Send
        self._send_smtp(msg, recipients)

    # ── Internal helpers ──────────────────────────────────────────────────

    @staticmethod
    def _subject(results: Dict, app_url: str) -> str:
        passed = results.get("passed", 0)
        failed = results.get("failed", 0)
        total  = results.get("total", 0)
        icon   = "all testcases passed" if failed == 0 else "Test execution failed"
        domain = app_url.split("//")[-1].split("/")[0]
        return f"{icon} Test Report | {domain} | {passed}/{total} Passed | {datetime.now().strftime('%Y-%m-%d %H:%M')}"

    def _build_html(self, results: Dict, app_url: str, timestamp: str) -> str:
        passed  = results.get("passed", 0)
        failed  = results.get("failed", 0)
        skipped = results.get("skipped", 0)
        total   = results.get("total", 0)
        duration = results.get("duration_seconds", 0)
        pass_pct = round(passed / total * 100, 1) if total else 0
        bar_color = "#2ecc71" if failed == 0 else "#e74c3c" if passed == 0 else "#f39c12"

        # Individual test rows
        test_rows = ""
        for tc_id, r in sorted((results.get("test_results") or {}).items()):
            badge_bg = {"PASS": "#2ecc71", "FAIL": "#e74c3c", "SKIP": "#f39c12"}.get(r.get("status", ""), "#95a5a6")
            err = r.get("error_message", "")[:120]
            test_rows += f"""
            <tr>
              <td style="padding:8px 12px;font-size:13px;border-bottom:1px solid #ecf0f1">{tc_id}</td>
              <td style="padding:8px 12px;font-size:13px;border-bottom:1px solid #ecf0f1">
                <span style="background:{badge_bg};color:#fff;padding:2px 10px;border-radius:12px;font-size:12px">{r.get("status","")}</span>
              </td>
              <td style="padding:8px 12px;font-size:13px;border-bottom:1px solid #ecf0f1;color:#7f8c8d">{r.get("executed_at","")}</td>
              <td style="padding:8px 12px;font-size:12px;color:#c0392b;border-bottom:1px solid #ecf0f1">{err}</td>
            </tr>"""

        return f"""<!DOCTYPE html>
<html>
<head><meta charset="UTF-8"></head>
<body style="margin:0;padding:0;font-family:'Segoe UI',Arial,sans-serif;background:#f4f6fb">
<table width="100%" cellpadding="0" cellspacing="0" style="background:#f4f6fb">
<tr><td align="center" style="padding:32px 16px">
<table width="640" cellpadding="0" cellspacing="0" style="background:#fff;border-radius:12px;overflow:hidden;box-shadow:0 4px 24px rgba(0,0,0,.1)">

  <!-- Header -->
  <tr><td style="background:linear-gradient(135deg,#1a3a6b 0%,#2980b9 100%);padding:32px 40px;color:#fff">
    <h1 style="margin:0 0 6px;font-size:26px">Test Automation Report</h1>
    <p style="margin:0;opacity:.85;font-size:14px">{app_url} &nbsp;|&nbsp; {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>
  </td></tr>

  <!-- Stats cards -->
  <tr><td style="padding:28px 40px 12px">
    <table width="100%" cellpadding="0" cellspacing="0">
      <tr>
        {"".join([
            f'<td align="center" style="background:#f8fafd;border-radius:10px;padding:16px;width:25%">'
            f'<div style="font-size:32px;font-weight:700;color:{c}">{v}</div>'
            f'<div style="font-size:12px;color:#7f8c8d;margin-top:4px">{l}</div></td>'
            for v, l, c in [
                (total, "Total", "#2980b9"),
                (passed, "Passed", "#2ecc71"),
                (failed, "Failed", "#e74c3c"),
                (skipped, "Skipped", "#f39c12"),
            ]
        ])}
      </tr>
    </table>
  </td></tr>

  <!-- Progress bar -->
  <tr><td style="padding:8px 40px 28px">
    <div style="background:#ecf0f1;border-radius:6px;height:12px;overflow:hidden">
      <div style="background:{bar_color};width:{pass_pct}%;height:100%;border-radius:6px"></div>
    </div>
    <p style="margin:6px 0 0;font-size:13px;color:#7f8c8d">{passed} of {total} passed ({pass_pct}%) &nbsp;|&nbsp; Duration: {duration}s</p>
  </td></tr>

  <!-- Results table -->
  <tr><td style="padding:0 40px 32px">
    <table width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse">
      <thead>
        <tr style="background:#1a3a6b;color:#fff">
          <th style="padding:10px 12px;font-size:13px;text-align:left">Test ID</th>
          <th style="padding:10px 12px;font-size:13px;text-align:left">Status</th>
          <th style="padding:10px 12px;font-size:13px;text-align:left">Executed At</th>
          <th style="padding:10px 12px;font-size:13px;text-align:left">Error</th>
        </tr>
      </thead>
      <tbody>
        {test_rows or '<tr><td colspan="4" style="text-align:center;color:#95a5a6;padding:20px">No individual results available</td></tr>'}
      </tbody>
    </table>
  </td></tr>

  <!-- Footer -->
  <tr><td style="background:#f8fafd;padding:20px 40px;text-align:center;border-top:1px solid #ecf0f1">
    <p style="margin:0;font-size:12px;color:#95a5a6">
      Please find the detailed Allure HTML report and Excel test case file attached.<br>
      Generated by Manual-to-Automation Engineering Agent
    </p>
  </td></tr>

</table>
</td></tr>
</table>
</body>
</html>"""

    @staticmethod
    def _attach_file(msg: MIMEMultipart, path: Path, mime_type: str):
        maintype, subtype = mime_type.split("/", 1)
        with open(path, "rb") as f:
            part = MIMEBase(maintype, subtype)
            part.set_payload(f.read())
        encoders.encode_base64(part)
        part.add_header("Content-Disposition", "attachment", filename=path.name)
        msg.attach(part)

    def _send_smtp(self, msg: MIMEMultipart, recipients: List[str]):
        context = ssl.create_default_context()
        with smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port) as server:
            server.ehlo()
            server.starttls(context=context)
            server.login(self.settings.smtp_user, self.settings.smtp_password)
            server.sendmail(
                self.settings.email_from or self.settings.smtp_user,
                recipients,
                msg.as_string(),
            )
