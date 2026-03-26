"""
Manual-to-Automation Engineering Agent v3.0
Flow:
  --build : Discover all pages, generate permanent POM framework
  --run   : Execute the built framework tests
  --clean : Remove all generated files
  Both --build and --run can be combined in one command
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
from agent.framework_builder import FrameworkBuilder
from utils.excel_handler import ExcelHandler
from utils.allure_reporter import AllureReporter
from utils.email_notifier import EmailNotifier
from config.settings import Settings


def print_banner():
    print("""
Manual-to-Automation Engineering Agent v3.0
Crawl DOM -> Login -> Discover Pages -> Build Framework -> Execute -> Report
    """)


def clean_generated_files():
    """Remove all generated tests, reports and auth state."""
    print("\n  Cleaning generated files ...")
    cleaned = []
    for folder in ["tests", "reports", "framework"]:
        p = Path(folder)
        if p.exists():
            shutil.rmtree(p)
            cleaned.append(folder)
    auth = Path(".auth_state.json")
    if auth.exists():
        auth.unlink()
        cleaned.append(".auth_state.json")
    if cleaned:
        print(f"  Cleaned: {', '.join(cleaned)}")
    else:
        print("  Nothing to clean — already fresh!")
    print()


async def run_v2_pipeline(app_url: str, module: str = None,
                          email_to: str = None, clean: bool = False):
    """Original v2 single-URL pipeline — kept for backward compatibility."""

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
        print(f"\n{'='*62}")
        print("  STEP 1 : DOM crawl and test case generation")
        print(f"{'='*62}")
        generator = TestCaseGenerator(settings)
        test_cases, scripts = await generator.generate(app_url=app_url, module=module)
        print(f"\n  {len(test_cases)} test cases  |  {len(scripts)} scripts")

        print(f"\n{'='*62}")
        print(f"  STEP 2 : Creating Excel file -> {excel_path}")
        print(f"{'='*62}")
        excel_handler = ExcelHandler()
        excel_handler.create(test_cases, excel_path)
        print(f"  Excel saved: {excel_path}")

        print(f"\n{'='*62}")
        print(f"  STEP 3 : Writing Playwright scripts -> {scripts_dir}")
        print(f"{'='*62}")
        converter = ScriptConverter(settings)
        script_files = converter.write(scripts, scripts_dir, app_url)
        print(f"  {len(script_files)} file(s) written")

        print(f"\n{'='*62}")
        print("  STEP 4 : Executing automation scripts")
        print(f"{'='*62}")
        executor = TestExecutor(allure_results_dir=allure_results)
        results = await executor.run(scripts_dir, app_url)
        print(f"  {results['passed']} passed  |  {results['failed']} failed")

        print(f"\n{'='*62}")
        print("  STEP 5 : Updating Excel with Pass/Fail status")
        print(f"{'='*62}")
        excel_handler.update_results(excel_path, results["test_results"])
        print("  Excel updated")

        print(f"\n{'='*62}")
        print("  STEP 6 : Generating Allure HTML report")
        print(f"{'='*62}")
        reporter = AllureReporter()
        report_path = reporter.generate(allure_results, allure_report)
        print(f"  Report: {report_path}")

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


async def run_v3_pipeline(app_url: str, build: bool, run_tests: bool,
                          suite: str = "all", email_to: str = None,
                          clean: bool = False):
    """V3 framework pipeline — builds permanent reusable framework."""

    if clean:
        clean_generated_files()

    print_banner()
    settings = Settings()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    framework_dir  = Path("framework")
    reports_dir    = Path(f"reports/{timestamp}")
    reports_dir.mkdir(parents=True, exist_ok=True)

    try:
        if build:
            print(f"\n{'='*62}")
            print("  BUILD : Discovering pages and generating framework")
            print(f"{'='*62}")
            builder = FrameworkBuilder(settings)
            await builder.build(app_url=app_url, output_dir=framework_dir)
            print(f"\n  Framework built at: {framework_dir}/")

        if run_tests:
            if not framework_dir.exists():
                print("  Framework not found — run with --build first")
                sys.exit(1)

            print(f"\n{'='*62}")
            print(f"  RUN : Executing {suite} tests")
            print(f"{'='*62}")

            allure_results = reports_dir / "allure-results"
            allure_results.mkdir(exist_ok=True)

            if suite == "all":
                test_path = framework_dir / "tests"
            else:
                test_path = framework_dir / "tests" / suite

            executor = TestExecutor(allure_results_dir=allure_results)
            results = await executor.run(test_path, app_url)
            print(f"  {results['passed']} passed  |  {results['failed']} failed")

            print(f"\n{'='*62}")
            print("  REPORT : Generating HTML report")
            print(f"{'='*62}")
            reporter = AllureReporter()
            report_path = reporter.generate(allure_results, reports_dir / "allure-report")
            print(f"  Report: {report_path}")

            if email_to or settings.email_recipients:
                print(f"\n{'='*62}")
                print("  EMAIL : Sending notification")
                print(f"{'='*62}")
                notifier = EmailNotifier(settings)
                notifier.send(
                    recipients=email_to or settings.email_recipients,
                    results=results,
                    app_url=app_url,
                    excel_path=None,
                    report_path=report_path,
                    timestamp=timestamp,
                )
                print(f"  Email sent")

            print(f"\n{'='*62}")
            print("  PIPELINE COMPLETE")
            print(f"{'='*62}")
            print(f"  Total   : {results['total']}")
            print(f"  Passed  : {results['passed']}")
            print(f"  Failed  : {results['failed']}")
            print(f"  Skipped : {results.get('skipped', 0)}")
            print(f"  Report  : {report_path}")
            print(f"{'='*62}\n")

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
        description="Manual-to-Automation Engineering Agent v3.0",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py --clean
  python main.py --url https://app.com                         (v2 mode)
  python main.py --url https://app.com --build                 (build framework)
  python main.py --url https://app.com --run                   (run framework tests)
  python main.py --url https://app.com --build --run           (build and run)
  python main.py --url https://app.com --run --suite smoke     (smoke only)
  python main.py --url https://app.com --build --email t@c.com
        """,
    )
    parser.add_argument("--url",    required=True,  help="Target web application URL")
    parser.add_argument("--module", help="Specific module to test (v2 mode only)")
    parser.add_argument("--email",  help="Email recipients, comma-separated")
    parser.add_argument("--clean",  action="store_true", help="Clean all generated files")
    parser.add_argument("--build",  action="store_true", help="Build the v3 framework")
    parser.add_argument("--run",    action="store_true", help="Run the v3 framework tests")
    parser.add_argument("--suite",  default="all",
                        choices=["all", "smoke", "regression", "sanity"],
                        help="Test suite to run (default: all)")

    args = parser.parse_args()

    # V3 mode if --build or --run is specified
    if args.build or args.run:
        asyncio.run(run_v3_pipeline(
            app_url=args.url,
            build=args.build,
            run_tests=args.run,
            suite=args.suite,
            email_to=args.email,
            clean=args.clean,
        ))
    else:
        # V2 mode — original single-URL pipeline
        asyncio.run(run_v2_pipeline(
            app_url=args.url,
            module=args.module,
            email_to=args.email,
            clean=args.clean,
        ))
