"""
Manual-to-Automation Engineering Agent v2.0
Flow:
  1. Crawl DOM
  2. Generate test cases and scripts
  3. Write Excel and scripts to disk
  4. Execute tests
  5. Generate Allure report
  6. Send email notification
"""

import asyncio
import argparse
import sys
import shutil
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent))

from agent.test_generator import TestCaseGenerator
from agent.script_converter import ScriptConverter
from agent.executor import TestExecutor
from utils.excel_handler import ExcelHandler
from utils.allure_reporter import AllureReporter
from utils.email_notifier import EmailNotifier
from config.settings import Settings


def print_banner():
    print("""
Manual-to-Automation Engineering Agent v2.0
Crawl DOM -> Generate -> Execute -> Report -> Email
    """)


def clean_generated_files():
    """Remove all generated tests, reports and auth state."""
    print("\n  Cleaning generated files ...")
    cleaned = []
    for folder in ["tests", "reports"]:
        p = Path(folder)
        if p.exists():
            shutil.rmtree(p)
            cleaned.append(folder)
    if cleaned:
        print(f"  Cleaned: {', '.join(cleaned)}")
    else:
        print("  Nothing to clean — already fresh!")
    print()


async def run_pipeline(app_url: str, module: str = None, email_to: str = None, clean: bool = False):

    if clean:
        clean_generated_files()

    print_banner()
    settings = Settings()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    excel_path     = Path(f"reports/test_cases_{timestamp}.xlsx")
    scripts_dir    = Path(f"tests/generated_{timestamp}")
    allure_results = Path(f"reports/allure-results_{timestamp}")
    allure_report  = Path(f"reports/allure-report_{timestamp}")

    excel_path.parent.mkdir(exist_ok=True, parents=True)
    scripts_dir.mkdir(parents=True, exist_ok=True)
    allure_results.mkdir(parents=True, exist_ok=True)

    try:
        # STEP 1: Crawl DOM and generate test cases and scripts
        print(f"\n{'='*62}")
        print("  STEP 1 : DOM crawl and test case generation")
        print(f"{'='*62}")
        generator = TestCaseGenerator(settings)
        test_cases, scripts = await generator.generate(app_url=app_url, module=module)
        print(f"\n  {len(test_cases)} test cases  |  {len(scripts)} scripts")

        # STEP 2: Create Excel file
        print(f"\n{'='*62}")
        print(f"  STEP 2 : Creating Excel file -> {excel_path}")
        print(f"{'='*62}")
        excel_handler = ExcelHandler()
        excel_handler.create(test_cases, excel_path)
        print(f"  Excel saved: {excel_path}")

        # STEP 3: Write scripts to disk
        print(f"\n{'='*62}")
        print(f"  STEP 3 : Writing Playwright scripts -> {scripts_dir}")
        print(f"{'='*62}")
        converter = ScriptConverter(settings)
        script_files = converter.write(scripts, scripts_dir, app_url)
        print(f"  {len(script_files)} file(s) written")

        # STEP 4: Execute tests
        print(f"\n{'='*62}")
        print("  STEP 4 : Executing automation scripts")
        print(f"{'='*62}")
        executor = TestExecutor(allure_results_dir=allure_results)
        results = await executor.run(scripts_dir, app_url)
        print(f"  {results['passed']} passed  |  {results['failed']} failed")

        # STEP 5: Update Excel with results
        print(f"\n{'='*62}")
        print("  STEP 5 : Updating Excel with Pass/Fail status")
        print(f"{'='*62}")
        excel_handler.update_results(excel_path, results["test_results"])
        print("  Excel updated")

        # STEP 6: Generate Allure report
        print(f"\n{'='*62}")
        print("  STEP 6 : Generating Allure HTML report")
        print(f"{'='*62}")
        reporter = AllureReporter()
        report_path = reporter.generate(allure_results, allure_report)
        print(f"  Report: {report_path}")

        # STEP 7: Send email notification
        if email_to or settings.email_recipients:
            print(f"\n{'='*62}")
            print("  STEP 7 : Sending email notification")
            print(f"{'='*62}")
            recipients = email_to or settings.email_recipients
            notifier = EmailNotifier(settings)
            notifier.send(
                recipients=recipients,
                results=results,
                app_url=app_url,
                excel_path=excel_path,
                report_path=report_path,
                timestamp=timestamp,
            )
            print(f"  Email sent to: {recipients}")

        # Summary
        print(f"\n{'='*62}")
        print("  PIPELINE COMPLETE")
        print(f"{'='*62}")
        print(f"  Total   : {results['total']}")
        print(f"  Passed  : {results['passed']}")
        print(f"  Failed  : {results['failed']}")
        print(f"  Skipped : {results.get('skipped', 0)}")
        print(f"  Excel   : {excel_path}")
        print(f"  Report  : {report_path}")
        print(f"{'='*62}\n")

        return results

    except Exception as e:
        print(f"\n  Pipeline failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":

    if "--clean" in sys.argv and len(sys.argv) == 2:
        clean_generated_files()
        sys.exit(0)

    parser = argparse.ArgumentParser(
        description="Manual-to-Automation Engineering Agent v2.0",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py --clean
  python main.py --url https://example.com
  python main.py --url https://app.example.com --module "Login"
  python main.py --url https://app.example.com --email team@company.com
  python main.py --url https://app.example.com --clean --url https://newapp.com
        """,
    )
    parser.add_argument("--url",    required=True, help="Target web application URL")
    parser.add_argument("--module", help="Specific module to test (optional)")
    parser.add_argument("--email",  help="Email recipients, comma-separated")
    parser.add_argument("--clean",  action="store_true",
                        help="Clean all generated files before running")

    args = parser.parse_args()

    asyncio.run(run_pipeline(
        app_url=args.url,
        module=args.module,
        email_to=args.email,
        clean=args.clean,
    ))
