import asyncio
import argparse
import shutil
import sys

from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).parent))

from config.settings import Settings

from agent.test_generator import TestCaseGenerator
from agent.script_converter import ScriptConverter
from agent.executor import TestExecutor
from agent.framework_builder import FrameworkBuilder

from utils.excel_handler import ExcelHandler
from utils.allure_reporter import AllureReporter
from utils.email_notifier import EmailNotifier


# ─────────────────────────────────────────────────────
# UI HELPERS
# ─────────────────────────────────────────────────────

LINE = "=" * 70


def banner():

    print(f"""
{LINE}

Manual-to-Automation Engineering Agent v4.0

Generate → Excel → Scripts → Execute → Report → Email

{LINE}
""")


def section(title):

    print(f"\n{LINE}")
    print(f"  {title}")
    print(f"{LINE}")


# ─────────────────────────────────────────────────────
# VALIDATION
# ─────────────────────────────────────────────────────

def validate_url(url: str):

    parsed = urlparse(url)

    if not parsed.scheme or not parsed.netloc:
        raise ValueError(f"Invalid URL: {url}")


def create_dirs(*paths):

    for p in paths:
        p.mkdir(parents=True, exist_ok=True)


# ─────────────────────────────────────────────────────
# CLEAN
# ─────────────────────────────────────────────────────

def clean():

    print("\n🧹 Cleaning generated artifacts...\n")

    cleaned = []

    for folder in ["tests", "reports", "framework"]:

        path = Path(folder)

        if path.exists():
            shutil.rmtree(path)
            cleaned.append(folder)

    auth = Path(".auth_state.json")

    if auth.exists():
        auth.unlink()
        cleaned.append(auth.name)

    if cleaned:
        print(f"✅ Removed: {', '.join(cleaned)}")
    else:
        print("Nothing to clean")


# ─────────────────────────────────────────────────────
# V2 PIPELINE
# ─────────────────────────────────────────────────────

async def run_v2_pipeline(
    app_url: str,
    module: str = None,
    email_to: str = None,
    clean_first: bool = False,
):

    if clean_first:
        clean()

    validate_url(app_url)

    banner()

    settings = Settings()

    settings.validate()

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    reports_dir = Path("reports")
    tests_dir = Path("tests")

    create_dirs(reports_dir, tests_dir)

    excel_path = reports_dir / f"test_cases_{timestamp}.xlsx"

    scripts_dir = tests_dir / f"generated_{timestamp}"

    allure_results = reports_dir / f"allure-results_{timestamp}"

    allure_report = reports_dir / f"allure-report_{timestamp}"

    create_dirs(
        scripts_dir,
        allure_results,
        allure_report
    )

    try:

        # STEP 1
        section("STEP 1 : Generating test cases")

        generator = TestCaseGenerator(settings)

        test_cases, scripts = await generator.generate(
            app_url=app_url,
            module=module,
        )

        print(f"✅ {len(test_cases)} test cases generated")
        print(f"✅ {len(scripts)} scripts generated")

        # STEP 2
        section("STEP 2 : Creating Excel")

        excel_handler = ExcelHandler()

        excel_handler.create(
            test_cases,
            excel_path
        )

        print(f"✅ Excel saved: {excel_path}")

        # STEP 3
        section("STEP 3 : Writing scripts")

        converter = ScriptConverter(settings)

        files = converter.write(
            scripts,
            scripts_dir,
            app_url
        )

        print(f"✅ {len(files)} files written")

        # STEP 4
        section("STEP 4 : Executing tests")

        executor = TestExecutor(
            allure_results_dir=allure_results
        )

        results = await executor.run(
            scripts_dir,
            app_url
        )

        print(f"✅ Passed : {results['passed']}")
        print(f"❌ Failed : {results['failed']}")

        # STEP 5
        section("STEP 5 : Updating Excel")

        excel_handler.update_results(
            excel_path,
            results["test_results"]
        )

        print("✅ Excel updated")

        # STEP 6
        section("STEP 6 : Generating Allure Report")

        reporter = AllureReporter()

        report_path = reporter.generate(
            allure_results,
            allure_report
        )

        print(f"✅ Report generated: {report_path}")

        # STEP 7
        recipients = email_to or settings.email_recipients

        if recipients and results["total"] > 0:

            section("STEP 7 : Sending Email")

            notifier = EmailNotifier(settings)

            notifier.send(
                recipients=recipients,
                results=results,
                app_url=app_url,
                excel_path=excel_path,
                report_path=report_path,
                timestamp=timestamp,
            )

            print(f"✅ Email sent to: {recipients}")

        # FINAL SUMMARY
        section("PIPELINE COMPLETE")

        print(f"Total   : {results['total']}")
        print(f"Passed  : {results['passed']}")
        print(f"Failed  : {results['failed']}")
        print(f"Skipped : {results['skipped']}")

        print(f"\n📄 Excel : {excel_path}")
        print(f"📊 Report: {report_path}")

        return results

    except KeyboardInterrupt:

        print("\n❌ Execution interrupted by user")
        sys.exit(1)

    except Exception as e:

        print(f"\n❌ Pipeline failed: {e}")

        import traceback

        traceback.print_exc()

        sys.exit(1)


# ─────────────────────────────────────────────────────
# V3 FRAMEWORK MODE
# ─────────────────────────────────────────────────────

async def run_v3_pipeline(
    app_url: str,
    build: bool,
    run_tests: bool,
    suite: str = "all",
    email_to: str = None,
    clean_first: bool = False,
):

    if clean_first:
        clean()

    validate_url(app_url)

    banner()

    settings = Settings()

    settings.validate()

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    framework_dir = Path("framework")

    reports_dir = Path(f"reports/{timestamp}")

    create_dirs(framework_dir, reports_dir)

    try:

        # BUILD
        if build:

            section("BUILD : Generating Framework")

            builder = FrameworkBuilder(settings)

            await builder.build(
                app_url=app_url,
                output_dir=framework_dir
            )

            print(f"✅ Framework built at: {framework_dir}")

        # RUN
        if run_tests:

            section(f"RUN : Executing {suite} suite")

            test_path = (
                framework_dir / "tests"
                if suite == "all"
                else framework_dir / "tests" / suite
            )

            allure_results = reports_dir / "allure-results"

            create_dirs(allure_results)

            executor = TestExecutor(
                allure_results_dir=allure_results
            )

            results = await executor.run(
                test_path,
                app_url
            )

            print(f"✅ Passed : {results['passed']}")
            print(f"❌ Failed : {results['failed']}")

            # REPORT
            section("REPORT : Generating HTML")

            reporter = AllureReporter()

            report_path = reporter.generate(
                allure_results,
                reports_dir / "allure-report"
            )

            print(f"✅ Report: {report_path}")

            # EMAIL
            recipients = email_to or settings.email_recipients

            if recipients and results["total"] > 0:

                section("EMAIL : Sending Notification")

                notifier = EmailNotifier(settings)

                notifier.send(
                    recipients=recipients,
                    results=results,
                    app_url=app_url,
                    excel_path=None,
                    report_path=report_path,
                    timestamp=timestamp,
                )

                print(f"✅ Email sent")

            section("PIPELINE COMPLETE")

            print(f"Total   : {results['total']}")
            print(f"Passed  : {results['passed']}")
            print(f"Failed  : {results['failed']}")

    except Exception as e:

        print(f"\n❌ Pipeline failed: {e}")

        import traceback

        traceback.print_exc()

        sys.exit(1)


# ─────────────────────────────────────────────────────
# ENTRYPOINT
# ─────────────────────────────────────────────────────

if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Manual-to-Automation Engineering Agent v4.0"
    )

    parser.add_argument(
        "--url",
        required=True,
        help="Target application URL"
    )

    parser.add_argument(
        "--module",
        help="Specific module name"
    )

    parser.add_argument(
        "--email",
        help="Recipients comma-separated"
    )

    parser.add_argument(
        "--clean",
        action="store_true"
    )

    parser.add_argument(
        "--build",
        action="store_true"
    )

    parser.add_argument(
        "--run",
        action="store_true"
    )

    parser.add_argument(
        "--suite",
        default="all",
        choices=["all", "smoke", "regression", "sanity"]
    )

    args = parser.parse_args()

    # clean-only mode
    if args.clean and len(sys.argv) == 2:
        clean()
        sys.exit(0)

    # framework mode
    if args.build or args.run:

        asyncio.run(
            run_v3_pipeline(
                app_url=args.url,
                build=args.build,
                run_tests=args.run,
                suite=args.suite,
                email_to=args.email,
                clean_first=args.clean,
            )
        )

    # standard pipeline
    else:

        asyncio.run(
            run_v2_pipeline(
                app_url=args.url,
                module=args.module,
                email_to=args.email,
                clean_first=args.clean,
            )
        )