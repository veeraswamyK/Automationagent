import os
from pathlib import Path
from dotenv import load_dotenv

# ✅ Explicitly load .env from project root
BASE_DIR = Path(__file__).resolve().parent.parent
env_path = BASE_DIR / ".env"

if env_path.exists():
    print(f"Loading .env from: {env_path}")
    load_dotenv(dotenv_path=env_path, override=True)
else:
    print("⚠️ .env file not found at:", env_path)

gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
print("DEBUG GEMINI KEY =", gemini_api_key[:10] if gemini_api_key else "EMPTY")

class Settings:
    """Central configuration — all keys loaded from environment / .env file."""

    # ── LLM ─────────────────────────────────────────────
    llm_provider: str = os.getenv("LLM_PROVIDER", "").lower()
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    llm_model: str = os.getenv("LLM_MODEL", "")

    # ── Email (SMTP) ─────────────────────────────────────
    smtp_host: str = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port: int = int(os.getenv("SMTP_PORT", "587"))
    smtp_user: str = os.getenv("SMTP_USER", "")
    smtp_password: str = os.getenv("SMTP_PASSWORD", "")
    email_from: str = os.getenv("EMAIL_FROM", smtp_user)
    email_recipients: str = os.getenv("EMAIL_RECIPIENTS", "")

    # ── Browser ──────────────────────────────────────────
    browser: str = os.getenv("BROWSER", "chromium")
    headless: bool = os.getenv("HEADLESS", "true").lower() == "true"
    slow_mo: int = int(os.getenv("SLOW_MO", "0"))

    # ── Test Generation ──────────────────────────────────
    min_test_cases: int = int(os.getenv("MIN_TEST_CASES", "6"))
    screenshot_on_failure: bool = os.getenv("SCREENSHOT_ON_FAILURE", "true").lower() == "true"

    # ── Allure ───────────────────────────────────────────
    allure_cli_path: str = os.getenv("ALLURE_CLI_PATH", "allure")

    def validate(self):
        """Raise if critical settings are missing."""
        errors = []

        if self.llm_provider == "openai" and not self.openai_api_key:
            errors.append("OPENAI_API_KEY is required when LLM_PROVIDER=openai")

        if self.llm_provider == "anthropic" and not self.anthropic_api_key:
            errors.append("ANTHROPIC_API_KEY is required when LLM_PROVIDER=anthropic")

        if self.llm_provider == "gemini" and not self.gemini_api_key:
            errors.append("GEMINI_API_KEY is required when LLM_PROVIDER=gemini")

        if errors:
            raise EnvironmentError(
                "Configuration errors:\n" + "\n".join(f"  - {e}" for e in errors)
            )