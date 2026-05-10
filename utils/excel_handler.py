from pathlib import Path
from typing import Any, Dict, List
from datetime import datetime

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter


HEADER_BG = "1F4E78"
HEADER_FG = "FFFFFF"

PASS_BG = "C6EFCE"
FAIL_BG = "FFC7CE"
SKIP_BG = "FFEB9C"

ALT_ROW_BG = "F7FBFF"
TITLE_BG = "2F75B5"


COLUMNS = [
    ("Test Case ID", 18),
    ("Module", 20),
    ("Title", 35),
    ("Type", 15),
    ("Priority", 15),
    ("Preconditions", 30),
    ("Steps", 60),
    ("Expected Result", 40),
    ("Test Data", 30),
    ("Status", 15),
    ("Actual Result", 40),
    ("Execution Time", 22),
    ("Error Message", 45),
    ("Screenshot", 35),
    ("Created At", 25),
]


class ExcelHandler:

    # ─────────────────────────────────────────────────────
    # CREATE WORKBOOK
    # ─────────────────────────────────────────────────────

    def create(self, test_cases: List[Dict[str, Any]], path: Path):

        self._validate_test_cases(test_cases)

        wb = openpyxl.Workbook()

        ws_summary = wb.active
        ws_summary.title = "Summary"

        self._build_summary(ws_summary, test_cases)

        ws_tc = wb.create_sheet("Test Cases")
        self._build_test_case_sheet(ws_tc, test_cases)

        wb.save(path)

    # ─────────────────────────────────────────────────────
    # VALIDATION
    # ─────────────────────────────────────────────────────

    def _validate_test_cases(self, test_cases):

        ids = set()

        for tc in test_cases:

            tc_id = tc.get("test_case_id")

            if not tc_id:
                raise ValueError("Missing test_case_id")

            if tc_id in ids:
                raise ValueError(f"Duplicate Test Case ID: {tc_id}")

            ids.add(tc_id)

    # ─────────────────────────────────────────────────────
    # SUMMARY SHEET
    # ─────────────────────────────────────────────────────

    def _build_summary(self, ws, test_cases):

        ws.merge_cells("A1:B1")

        title = ws["A1"]
        title.value = "AI Automation Execution Summary"

        title.font = Font(bold=True, size=16, color="FFFFFF")
        title.fill = PatternFill("solid", fgColor=TITLE_BG)
        title.alignment = Alignment(horizontal="center")

        rows = [
            ("Generated At", datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
            ("Total Cases", len(test_cases)),
            ("Execution Status", "Pending"),
        ]

        for idx, (label, value) in enumerate(rows, start=3):
            ws[f"A{idx}"] = label
            ws[f"B{idx}"] = value

            ws[f"A{idx}"].font = Font(bold=True)

        ws.column_dimensions["A"].width = 30
        ws.column_dimensions["B"].width = 40

    # ─────────────────────────────────────────────────────
    # TEST CASE SHEET
    # ─────────────────────────────────────────────────────

    def _build_test_case_sheet(self, ws, test_cases):

        ws.freeze_panes = "A3"

        ws.merge_cells(f"A1:{get_column_letter(len(COLUMNS))}1")

        title = ws["A1"]
        title.value = "Generated Test Cases"

        title.font = Font(bold=True, size=14, color="FFFFFF")
        title.fill = PatternFill("solid", fgColor=TITLE_BG)
        title.alignment = Alignment(horizontal="center")

        # Header row
        for idx, (name, width) in enumerate(COLUMNS, start=1):

            cell = ws.cell(row=2, column=idx, value=name)

            cell.font = Font(bold=True, color=HEADER_FG)
            cell.fill = PatternFill("solid", fgColor=HEADER_BG)
            cell.alignment = Alignment(horizontal="center", wrap_text=True)

            ws.column_dimensions[get_column_letter(idx)].width = width

        # Data rows
        for row_idx, tc in enumerate(test_cases, start=3):

            fill = ALT_ROW_BG if row_idx % 2 == 0 else "FFFFFF"

            row = [
                tc.get("test_case_id", ""),
                tc.get("module", ""),
                tc.get("title", ""),
                tc.get("type", ""),
                tc.get("priority", ""),
                tc.get("preconditions", ""),
                self._safe_multiline(tc.get("steps", [])),
                tc.get("expected_result", ""),
                self._safe_test_data(tc.get("test_data")),
                "",
                "",
                "",
                "",
                "",
                tc.get("created_at", ""),
            ]

            for col_idx, value in enumerate(row, start=1):

                value = self._safe_value(value)

                cell = ws.cell(row=row_idx, column=col_idx, value=value)

                cell.fill = PatternFill("solid", fgColor=fill)
                cell.alignment = Alignment(wrap_text=True, vertical="top")
                cell.font = Font(size=10)

            ws.row_dimensions[row_idx].height = 80

        # Auto-filter
        ws.auto_filter.ref = f"A2:{get_column_letter(len(COLUMNS))}{ws.max_row}"

    # ─────────────────────────────────────────────────────
    # UPDATE RESULTS
    # ─────────────────────────────────────────────────────

    def update_results(self, path: Path, results: Dict[str, Dict]):

        wb = openpyxl.load_workbook(path)

        ws = wb["Test Cases"]

        col_map = {
            ws.cell(row=2, column=i).value: i
            for i in range(1, ws.max_column + 1)
        }

        for row in range(3, ws.max_row + 1):

            tc_id = str(
                ws.cell(row=row, column=col_map["Test Case ID"]).value
            ).strip()

            if tc_id not in results:
                continue

            result = results[tc_id]

            status = result.get("status", "SKIP")

            # Status
            status_cell = ws.cell(
                row=row,
                column=col_map["Status"],
                value=status
            )

            if status == "PASS":
                status_cell.fill = PatternFill("solid", fgColor=PASS_BG)

            elif status == "FAIL":
                status_cell.fill = PatternFill("solid", fgColor=FAIL_BG)

            else:
                status_cell.fill = PatternFill("solid", fgColor=SKIP_BG)

            status_cell.font = Font(bold=True)

            # Actual Result
            ws.cell(
                row=row,
                column=col_map["Actual Result"],
                value=self._safe_value(
                    result.get("actual_result", status)
                )
            )

            # Execution Time
            ws.cell(
                row=row,
                column=col_map["Execution Time"],
                value=result.get(
                    "executed_at",
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                )
            )

            # Error
            ws.cell(
                row=row,
                column=col_map["Error Message"],
                value=self._safe_value(
                    result.get("error_message", "")
                )
            )

            # Screenshot hyperlink
            screenshot = result.get("screenshot")

            if screenshot:
                cell = ws.cell(
                    row=row,
                    column=col_map["Screenshot"],
                    value="Open Screenshot"
                )

                cell.hyperlink = screenshot
                cell.style = "Hyperlink"

        self._update_summary(wb, results)

        wb.save(path)

    # ─────────────────────────────────────────────────────
    # UPDATE SUMMARY
    # ─────────────────────────────────────────────────────

    def _update_summary(self, wb, results):

        ws = wb["Summary"]

        passed = sum(
            1 for r in results.values()
            if r.get("status") == "PASS"
        )

        failed = sum(
            1 for r in results.values()
            if r.get("status") == "FAIL"
        )

        skipped = sum(
            1 for r in results.values()
            if r.get("status") == "SKIP"
        )

        ws["B5"] = "Completed"
        ws["B6"] = passed
        ws["B7"] = failed
        ws["B8"] = skipped
        ws["B9"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        labels = [
            "Execution Status",
            "Passed",
            "Failed",
            "Skipped",
            "Completed At"
        ]

        for idx, label in enumerate(labels, start=5):
            ws[f"A{idx}"] = label
            ws[f"A{idx}"].font = Font(bold=True)

    # ─────────────────────────────────────────────────────
    # HELPERS
    # ─────────────────────────────────────────────────────

    def _safe_multiline(self, steps):

        if not steps:
            return ""

        if isinstance(steps, str):
            return steps

        return "\n".join(
            f"{i+1}. {self._safe_value(step)}"
            for i, step in enumerate(steps)
        )

    def _safe_test_data(self, data):

        if not data:
            return ""

        if isinstance(data, dict):
            return "\n".join(
                f"{k}: {v}" for k, v in data.items()
            )

        return str(data)

    def _safe_value(self, value):

        if value is None:
            return ""

        if isinstance(value, (list, dict)):
            return str(value)

        value = str(value)

        # Excel-safe cleanup
        value = value.replace("\x00", "")

        return value[:32000]