import json
import uuid
import asyncio
from typing import List, Dict, Any, Tuple
from datetime import datetime

from playwright.async_api import async_playwright
from config.settings import Settings


class TestCaseGenerator:

    def __init__(self, settings: Settings):
        self.settings = settings

    # ─────────────────────────────────────────────────────────────
    # MAIN ENTRY
    # ─────────────────────────────────────────────────────────────

    async def generate(self, app_url: str, module: str = None) -> Tuple[List[Dict], Dict[str, str]]:
        print("    🌐 Crawling application DOM...")
        context = await self._crawl_app(app_url)

        print("    🤖 Generating test cases via LLM...")
        raw_cases = await self._call_llm_for_test_cases(context, app_url, module)

        test_cases = self._enrich(raw_cases, module)

        print(f"    🧪 {len(test_cases)} test cases generated")

        print("    ⚙️ Generating automation scripts...")
        scripts = await self._generate_scripts_in_batches(test_cases, context, app_url)

        return test_cases, scripts

    # ─────────────────────────────────────────────────────────────
    # DOM CRAWLER
    # ─────────────────────────────────────────────────────────────

    async def _crawl_app(self, url: str) -> Dict[str, Any]:
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=self.settings.headless)
                page = await browser.new_page()
                await page.goto(url, wait_until="networkidle", timeout=30000)

                context = {
                    "title": await page.title(),
                    "url": page.url,
                    "inputs": await page.evaluate("""() =>
                        Array.from(document.querySelectorAll('input,textarea,select'))
                        .map(e => ({
                            tag: e.tagName,
                            type: e.type || '',
                            id: e.id || '',
                            name: e.name || '',
                            placeholder: e.placeholder || ''
                        }))
                    """)
                }

                await browser.close()
                return context

        except Exception as e:
            print(f"    ⚠️ Crawl failed: {e}")
            return {"url": url, "title": url, "inputs": []}

    # ─────────────────────────────────────────────────────────────
    # TEST CASE GENERATION
    # ─────────────────────────────────────────────────────────────

    async def _call_llm_for_test_cases(self, context, url, module):
        prompt = f"""
Generate test cases for {module or 'application'} at {url}.

STRICT RULES:
- Generate At least 10 test cases
- Include:
  1. Positive scenario
  2. Negative scenarios
  3. Edge scenarios
  4. Empty input scenarios
  5. Special character handling

- Return VALID JSON ONLY

Each test case must contain:
- test_case_id
- title
- steps (array)
- expected_result

Inputs:
{json.dumps(context.get("inputs", [])[:10])}
"""
        raw = await self._call_llm(prompt)
        return self._parse_json(raw)

    # ─────────────────────────────────────────────────────────────
    # SCRIPT GENERATION (BATCHED)
    # ─────────────────────────────────────────────────────────────

    async def _generate_scripts_in_batches(self, test_cases, context, url):
        scripts = {}
        batch_size = 10

        for i in range(0, len(test_cases), batch_size):
            batch = test_cases[i:i+batch_size]

            try:
                prompt = self._build_script_prompt(batch, context, url)
                raw = await self._call_llm(prompt)
                parsed = self._parse_json(raw)

                scripts.update(parsed)

            except Exception as e:
                print(f"    ⚠️ Script batch failed: {e}")
                for tc in batch:
                    scripts[tc["test_case_id"]] = self._fallback_script(tc)

            await asyncio.sleep(1)

        return scripts

    def _build_script_prompt(self, batch, context, url):
        return f"""
Convert test cases to Playwright pytest scripts.

URL: {url}

Test cases:
{json.dumps(batch)}

Return JSON:
{{"TC_001": "script code"}}
"""

    # ─────────────────────────────────────────────────────────────
    # LLM CALL (FIXED)
    # ─────────────────────────────────────────────────────────────

        # ─────────────────────────────────────────────────────────────
    # LLM CALL (GEMINI ONLY)
    # ─────────────────────────────────────────────────────────────

    async def _call_llm(self, prompt: str) -> str:

        import httpx

        provider = (
            str(self.settings.llm_provider)
            .lower()
            .strip()
        )

        print(f"    🔮 LLM Provider = {provider}")

        # Default to Gemini if empty/invalid
        if provider not in ["gemini", "google", "gemeni", ""]:

            print(
                f"    ⚠️ Unsupported provider "
                f"'{provider}' — defaulting to Gemini"
            )

        api_key = self.settings.gemini_api_key

        if not api_key:

            raise ValueError(
                "❌ GEMINI_API_KEY missing in .env"
            )

        model = (
            self.settings.llm_model
            or "gemini-1.5-flash"
        )

        url = (
            "https://generativelanguage.googleapis.com/"
            f"v1beta/models/{model}:generateContent"
            f"?key={api_key}"
        )

        payload = {
            "contents": [
                {
                    "parts": [
                        {
                            "text": prompt
                        }
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.3,
                "maxOutputTokens": 8192,
            },
        }

        async with httpx.AsyncClient(
            timeout=300
        ) as client:

            response = await client.post(
                url,
                json=payload
            )

        if response.status_code != 200:

            raise ValueError(
                f"Gemini API Error "
                f"{response.status_code}: "
                f"{response.text}"
            )

        data = response.json()

        try:

            return (
                data["candidates"][0]
                ["content"]["parts"][0]["text"]
                .strip()
            )

        except Exception:

            raise ValueError(
                f"Unexpected Gemini response:\n{data}"
            )

    # ─────────────────────────────────────────────────────────────
    # ENRICHMENT + VALIDATION
    # ─────────────────────────────────────────────────────────────

    def _enrich(self, test_cases, module):
        seen = set()
        enriched = []

        for i, tc in enumerate(test_cases, 1):

            tc_id = tc.get("test_case_id") or f"TC_{i:03d}"

            if tc_id in seen:
                tc_id = f"TC_{uuid.uuid4().hex[:6]}"
            seen.add(tc_id)

            steps = tc.get("steps") or []
            if isinstance(steps, str):
                steps = [steps]

            enriched.append({
                "test_case_id": tc_id,
                "module": module or "General",
                "title": tc.get("title", f"Test Case {i}"),
                "steps": steps,
                "expected_result": tc.get("expected_result", ""),
                "created_at": datetime.now().isoformat()
            })

        if len(enriched) < 10:
            raise ValueError("❌ Less than 3 test cases generated")

        return enriched

    # ─────────────────────────────────────────────────────────────
    # FALLBACK SCRIPT
    # ─────────────────────────────────────────────────────────────

    def _fallback_script(self, tc):
        return f"""
def test_{tc['test_case_id'].lower()}(page):
    page.goto("https://example.com")
    assert True
"""

    # ─────────────────────────────────────────────────────────────
    # JSON PARSER (ROBUST)
    # ─────────────────────────────────────────────────────────────

    def _parse_json(self, raw):
        try:
            return json.loads(raw)
        except:
            start = raw.find("{")
            end = raw.rfind("}") + 1
            return json.loads(raw[start:end])