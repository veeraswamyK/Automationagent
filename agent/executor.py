import asyncio
import json
import os
import re
import sys

from datetime import datetime
from pathlib import Path
from typing import Dict, Any


class TestExecutor:

    def __init__(self, allure_results_dir: Path):

        self.allure_results_dir = allure_results_dir

        self.allure_results_dir.mkdir(
            parents=True,
            exist_ok=True
        )

    # ─────────────────────────────────────────────────────
    # MAIN EXECUTION
    # ─────────────────────────────────────────────────────

    async def run(
        self,
        scripts_dir: Path,
        app_url: str
    ) -> Dict[str, Any]:

        test_files = list(scripts_dir.glob("test_*.py"))

        if not test_files:
            print("    ⚠️ No test files found")
            return self._empty_results()

        print(f"    📋 {len(test_files)} test files found")

        cmd = [
            sys.executable,
            "-m",
            "pytest",
            str(scripts_dir),
            "--tb=short",
            "-v",
            f"--alluredir={self.allure_results_dir}",
            "--maxfail=20",
        ]

        env = {
            **os.environ,
            "APP_URL": app_url
        }

        start = datetime.now()

        print("    🚀 Starting pytest execution...")

        try:

            process = await asyncio.wait_for(

                asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    env=env,
                ),

                timeout=60

            )

            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=1800
            )

        except asyncio.TimeoutError:

            print("    ❌ Execution timed out")

            return {
                **self._empty_results(),
                "stderr": "Execution timed out"
            }

        duration = (
            datetime.now() - start
        ).total_seconds()

        stdout_text = stdout.decode(
            "utf-8",
            errors="replace"
        )

        stderr_text = stderr.decode(
            "utf-8",
            errors="replace"
        )

        self._write_execution_log(stdout_text, stderr_text)

        # Console summary only
        self._print_summary(stdout_text)

        # Parse results
        results = self._parse_pytest_output(stdout_text)

        # Allure enrich
        results = self._enrich_from_allure(results)

        # Screenshot fallback
        self._attach_screenshots(results)

        passed = sum(
            1 for r in results.values()
            if r["status"] == "PASS"
        )

        failed = sum(
            1 for r in results.values()
            if r["status"] == "FAIL"
        )

        skipped = sum(
            1 for r in results.values()
            if r["status"] == "SKIP"
        )

        return {
            "total": passed + failed + skipped,
            "passed": passed,
            "failed": failed,
            "skipped": skipped,
            "duration_seconds": round(duration, 2),
            "test_results": results,
            "executed_at": datetime.now().isoformat(),
            "raw_output": stdout_text,
            "stderr": stderr_text[:5000],
        }

    # ─────────────────────────────────────────────────────
    # PYTEST OUTPUT PARSER
    # ─────────────────────────────────────────────────────

    def _parse_pytest_output(
        self,
        output: str
    ) -> Dict[str, Dict]:

        results = {}

        for line in output.splitlines():

            line = line.strip()

            if "::" not in line:
                continue

            status = None

            if "PASSED" in line:
                status = "PASS"

            elif "FAILED" in line:
                status = "FAIL"

            elif "SKIPPED" in line:
                status = "SKIP"

            if not status:
                continue

            tc_id = self._extract_tc_id(line)

            results[tc_id] = {
                "status": status,
                "executed_at": datetime.now().strftime(
                    "%Y-%m-%d %H:%M:%S"
                ),
                "actual_result": line,
                "error_message": "",
                "screenshot": "",
            }

        return results

    # ─────────────────────────────────────────────────────
    # ALLURE ENRICHMENT
    # ─────────────────────────────────────────────────────

    def _enrich_from_allure(
        self,
        results: Dict[str, Dict]
    ) -> Dict[str, Dict]:

        for file in self.allure_results_dir.glob("*-result.json"):

            try:

                data = json.loads(
                    file.read_text(encoding="utf-8")
                )

            except Exception:
                continue

            tc_id = self._extract_tc_id(
                data.get("name", "")
            )

            status_map = {
                "passed": "PASS",
                "failed": "FAIL",
                "broken": "FAIL",
                "skipped": "SKIP",
            }

            status = status_map.get(
                data.get("status"),
                "FAIL"
            )

            error = ""

            if data.get("statusDetails"):
                error = data["statusDetails"].get(
                    "message",
                    ""
                )[:1000]

            results[tc_id] = {
                "status": status,
                "executed_at": self._safe_timestamp(
                    data.get("stop")
                ),
                "actual_result": data.get("name", ""),
                "error_message": error,
                "screenshot": self._find_attachment(data),
            }

        return results

    # ─────────────────────────────────────────────────────
    # SCREENSHOT FALLBACK
    # ─────────────────────────────────────────────────────

    def _attach_screenshots(self, results):

        screenshot_dir = Path(
            "reports/screenshots"
        )

        if not screenshot_dir.exists():
            return

        for tc_id in results:

            if results[tc_id].get("screenshot"):
                continue

            matches = list(
                screenshot_dir.glob(f"*{tc_id.lower()}*.png")
            )

            if matches:
                results[tc_id]["screenshot"] = str(matches[0])

    # ─────────────────────────────────────────────────────
    # HELPERS
    # ─────────────────────────────────────────────────────

    def _write_execution_log(
        self,
        stdout_text,
        stderr_text
    ):

        logs_dir = Path("reports/logs")

        logs_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        log_file = logs_dir / (
            f"execution_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
        )

        log_file.write_text(
            f"STDOUT:\n{stdout_text}\n\nSTDERR:\n{stderr_text}",
            encoding="utf-8"
        )

    def _print_summary(self, output):

        for line in output.splitlines():

            if (
                "passed" in line.lower()
                or "failed" in line.lower()
            ):
                print(f"    📊 {line}")

    @staticmethod
    def _extract_tc_id(text: str) -> str:

        match = re.search(
            r"(TC[_-]?\d+)",
            text,
            re.IGNORECASE
        )

        if match:
            return match.group(1).upper()

        # fallback
        cleaned = (
            text.replace("::", "_")
            .replace("/", "_")
            .replace(".py", "")
        )

        return cleaned[:80]

    @staticmethod
    def _find_attachment(data):

        for att in data.get("attachments", []):

            source = att.get("source", "")

            if source.endswith(".png"):
                return source

        for step in data.get("steps", []):

            for att in step.get("attachments", []):

                source = att.get("source", "")

                if source.endswith(".png"):
                    return source

        return ""

    @staticmethod
    def _safe_timestamp(ms):

        if not ms:
            return ""

        try:
            return datetime.fromtimestamp(
                ms / 1000
            ).strftime("%Y-%m-%d %H:%M:%S")

        except Exception:
            return ""

    @staticmethod
    def _empty_results():

        return {
            "total": 0,
            "passed": 0,
            "failed": 0,
            "skipped": 0,
            "duration_seconds": 0,
            "test_results": {},
            "executed_at": datetime.now().isoformat(),
            "raw_output": "",
            "stderr": "",
        }