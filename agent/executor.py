"""
Test Executor — runs generated Playwright pytest scripts and collects results.
"""

import asyncio
import json
import subprocess
import sys
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List


class TestExecutor:
    """Runs pytest with allure and captures structured results."""

    def __init__(self, allure_results_dir: Path):
        self.allure_results_dir = allure_results_dir
        self.allure_results_dir.mkdir(parents=True, exist_ok=True)

    async def run(self, scripts_dir: Path, app_url: str) -> Dict[str, Any]:
        """Execute all generated test scripts via pytest."""

        # Find all test files
        test_files = list(scripts_dir.glob("test_*.py"))
        if not test_files:
            print(f"    ⚠️  No test files found in {scripts_dir}")
            return self._empty_results()

        print(f"    📋 Found {len(test_files)} test files")

        cmd = [
            sys.executable, "-m", "pytest",
            str(scripts_dir),
            f"--alluredir={self.allure_results_dir}",
            "--tb=short",
            "-v",
            "--timeout=60",
            "--ignore=" + str(scripts_dir / "pages"),  # ignore pages folder
        ]

        print(f"    🚀 Running pytest ...")

        start = datetime.now()

        env = {**os.environ, "APP_URL": app_url}

        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env,
        )
        stdout, stderr = await process.communicate()
        duration = (datetime.now() - start).total_seconds()

        stdout_text = stdout.decode("utf-8", errors="replace")
        stderr_text = stderr.decode("utf-8", errors="replace")

        # Print output
        for line in stdout_text.splitlines():
            print(f"    {line}")
        if stderr_text.strip():
            for line in stderr_text.splitlines()[:10]:
                print(f"    ⚠️  {line}")

        # Parse results
        test_results = self._parse_pytest_output(stdout_text)

        # Enrich from allure JSON if available
        test_results = self._enrich_from_allure(test_results)

        passed  = sum(1 for r in test_results.values() if r["status"] == "PASS")
        failed  = sum(1 for r in test_results.values() if r["status"] == "FAIL")
        skipped = sum(1 for r in test_results.values() if r["status"] == "SKIP")

        # If pytest summary line exists, use it
        summary = self._parse_summary_line(stdout_text)
        if summary and not test_results:
            passed  = summary.get("passed", 0)
            failed  = summary.get("failed", 0)
            skipped = summary.get("skipped", 0)
            # Create dummy result entries
            for i in range(passed):
                test_results[f"PASS_{i}"] = {"status": "PASS", "test_name": f"test_{i}", "executed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "error_message": "", "screenshot": ""}
            for i in range(failed):
                test_results[f"FAIL_{i}"] = {"status": "FAIL", "test_name": f"test_fail_{i}", "executed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "error_message": "See pytest output", "screenshot": ""}

        return {
            "total": passed + failed + skipped,
            "passed": passed,
            "failed": failed,
            "skipped": skipped,
            "duration_seconds": round(duration, 2),
            "exit_code": process.returncode,
            "test_results": test_results,
            "raw_output": stdout_text,
            "stderr": stderr_text,
            "executed_at": datetime.now().isoformat(),
        }

    def _parse_pytest_output(self, output: str) -> Dict[str, Dict]:
        """Parse pytest -v output lines."""
        results = {}
        for line in output.splitlines():
            line = line.strip()
            for status_kw, mapped in [
                ("PASSED", "PASS"), ("FAILED", "FAIL"),
                ("SKIPPED", "SKIP"), ("ERROR", "FAIL")
            ]:
                if status_kw in line and "::" in line:
                    parts = line.split()
                    if parts:
                        test_id = parts[0].split("::")[-1]
                        tc_id = self._extract_tc_id(test_id)
                        results[tc_id] = {
                            "status": mapped,
                            "test_name": test_id,
                            "executed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                            "error_message": "",
                            "screenshot": "",
                        }
                    break
        return results

    def _parse_summary_line(self, output: str) -> Dict:
        """Parse the final pytest summary line like: 5 passed, 2 failed in 10.3s"""
        import re
        for line in output.splitlines():
            if "passed" in line or "failed" in line or "error" in line:
                result = {}
                for keyword in ["passed", "failed", "skipped", "error"]:
                    match = re.search(rf"(\d+)\s+{keyword}", line)
                    if match:
                        result[keyword] = int(match.group(1))
                if result:
                    return result
        return {}

    def _enrich_from_allure(self, results: Dict[str, Dict]) -> Dict[str, Dict]:
        """Read allure JSON result files for richer details."""
        for result_file in self.allure_results_dir.glob("*-result.json"):
            try:
                data = json.loads(result_file.read_text(encoding="utf-8"))
                name = data.get("name", "")
                tc_id = self._extract_tc_id(name)
                status_map = {
                    "passed": "PASS", "failed": "FAIL",
                    "broken": "FAIL", "skipped": "SKIP",
                }
                status = status_map.get(data.get("status", ""), "FAIL")
                error_msg = ""
                if data.get("statusDetails"):
                    error_msg = data["statusDetails"].get("message", "")
                results[tc_id] = {
                    "status": status,
                    "test_name": name,
                    "executed_at": datetime.fromtimestamp(
                        data.get("stop", 0) / 1000
                    ).strftime("%Y-%m-%d %H:%M:%S") if data.get("stop") else "",
                    "error_message": error_msg[:500],
                    "screenshot": self._find_attachment(data, "png"),
                    "duration_ms": data.get("stop", 0) - data.get("start", 0),
                }
            except Exception:
                continue
        return results

    @staticmethod
    def _extract_tc_id(name: str) -> str:
        import re
        match = re.search(r"(TC[_-]?\d+)", name, re.IGNORECASE)
        return match.group(1).upper() if match else name

    @staticmethod
    def _find_attachment(allure_data: dict, ext: str) -> str:
        for step in allure_data.get("steps", []):
            for att in step.get("attachments", []):
                if att.get("source", "").endswith(ext):
                    return att["source"]
        return ""

    @staticmethod
    def _empty_results() -> Dict[str, Any]:
        return {
            "total": 0, "passed": 0, "failed": 0, "skipped": 0,
            "duration_seconds": 0, "exit_code": 0,
            "test_results": {}, "raw_output": "", "stderr": "",
            "executed_at": datetime.now().isoformat(),
        }