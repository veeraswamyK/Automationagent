#  Manual-to-Automation Engineering Agent v1

**One repo. One command. Full pipeline.**

> Generate structured test cases → Excel → Playwright scripts → Execute → Allure Report → Email

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        main.py                              │
│           Single entry point — one command runs all         │
└──────────┬──────────────────────────────────────────────────┘
           │
    ┌──────▼──────┐    ┌─────────────┐    ┌──────────────┐
    │  1. AI Test │    │  2. Excel   │    │  3. Script   │
    │  Generator  │───►│  Creator    │───►│  Converter   │
    │  (LLM+PW)  │    │  (openpyxl) │    │  (LLM+POM)  │
    └─────────────┘    └─────────────┘    └──────┬───────┘
                                                  │
    ┌─────────────┐    ┌─────────────┐    ┌──────▼───────┐
    │  6. Email   │    │  5. Excel   │    │  4. Execute  │
    │  Notifier   │◄───│  Updater    │◄───│  (pytest+PW) │
    │  (SMTP)    │    │  (results)  │    │              │
    └─────────────┘    └─────────────┘    └──────┬───────┘
                                                  │
                                         ┌────────▼──────┐
                                         │  Allure Report │
                                         │  (HTML/CLI)    │
                                         └───────────────┘
```

---

## Quick Start

### 1. Install dependencies

```bash
# Clone and setup
cd ai-test-agent

# Install Python dependencies
pip install -r requirements.txt

# Install Playwright browsers
playwright install chromium

# (Optional) Install Allure CLI for full reports
# Mac:   brew install allure
# Linux: https://allurereport.org/docs/install/
```

### 2. Configure

```bash
cp .env.example .env
# Edit .env with your LLM API key, SMTP credentials, etc.
```

### 3. Run

```bash
# Basic — test any URL
python main.py --url https://your-app.com

# With specific module
python main.py --url https://your-app.com --module "Login"

# With email notification
python main.py --url https://your-app.com --email qa@company.com

# Multiple recipients
python main.py --url https://your-app.com --email "qa@co.com,dev@co.com"
```

---

## Pipeline Steps

| Step | What happens |
|------|-------------|
| **1. Generate** | LLM crawls the app via Playwright, understands page structure, generates test cases (positive, negative, boundary) |
| **2. Excel** | Creates a formatted `.xlsx` with all test cases, columns: ID, Module, Title, Steps, Expected Result, Status, etc. |
| **3. Convert** | LLM generates Playwright pytest scripts with POM pattern + Allure annotations per test case |
| **4. Execute** | Runs scripts via `pytest --alluredir`, captures results, screenshots on failure |
| **5. Update** | Writes Pass/Fail status, actual results, timestamps back into the same Excel file |
| **6. Report** | Generates Allure HTML report (uses CLI if installed, otherwise built-in HTML) |
| **7. Email** | Sends rich HTML email with summary stats + attaches Excel + Allure report |

---

## Configuration Reference

All settings in `.env`:

| Variable | Default | Description |
|----------|---------|-------------|
| `LLM_PROVIDER` | `openai` | `openai` \| `anthropic` \| `gemini` |
| `LLM_MODEL` | `gpt-4o` | Model to use for generation |
| `OPENAI_API_KEY` | — | Your OpenAI key |
| `ANTHROPIC_API_KEY` | — | Your Anthropic key |
| `GEMINI_API_KEY` | — | Your Google Gemini key |
| `SMTP_HOST` | `smtp.gmail.com` | SMTP server |
| `SMTP_PORT` | `587` | SMTP port |
| `SMTP_USER` | — | Your email address |
| `SMTP_PASSWORD` | — | App password (not account password) |
| `EMAIL_FROM` | = SMTP_USER | Sender address |
| `EMAIL_RECIPIENTS` | — | Default recipients |
| `BROWSER` | `chromium` | `chromium` \| `firefox` \| `webkit` |
| `HEADLESS` | `true` | Run browsers headlessly |
| `MIN_TEST_CASES` | `6` | Minimum cases to generate |
| `SCREENSHOT_ON_FAILURE` | `true` | Screenshot on test failure |

---

## Output Files

```
reports/
├── test_cases_<timestamp>.xlsx          # Test cases + results
├── allure-results_<timestamp>/          # Raw allure JSON
│   └── *.json
├── allure-report_<timestamp>/           # HTML report
│   └── allure_report.html (or index.html if CLI)
├── screenshots/
│   └── test_name_FAILED.png
└── videos/                              # (when headless=false)

tests/
└── generated_<timestamp>/
    ├── conftest.py
    ├── pages/
    │   └── base_page.py
    └── test_tc_*.py
```

---

## Gmail Setup (App Password)

1. Enable 2-Factor Authentication on your Google account
2. Go to [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)
3. Generate an App Password for "Mail"
4. Use that 16-character password as `SMTP_PASSWORD` in `.env`

---

## Works With Any Web App

The agent dynamically:
- Crawls the provided URL
- Discovers forms, buttons, navigation, and page structure
- Adapts test case generation to the actual app
- No hardcoded selectors in the agent itself — all generated by LLM

### Tested application types:
- CRM / ERP systems
- E-commerce platforms
- Admin dashboards
- Login / authentication flows
- CRUD forms (employees, products, customers, etc.)
- Any publicly accessible web application
"# Automationagent" 
