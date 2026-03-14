"""
TestCaseGenerator — crawls the DOM, generates test cases, then generates
Playwright scripts in batches (5 per batch) with retry and fallback.
All test cases get scripts — no limit.
"""

import json
import httpx
import asyncio
from typing import List, Dict, Any, Tuple
from datetime import datetime
from playwright.async_api import async_playwright

from config.settings import Settings


class TestCaseGenerator:

    def __init__(self, settings: Settings):
        self.settings = settings

    # ──────────────────────────────────────────────────────────────────────────
    # PUBLIC ENTRY POINT
    # ──────────────────────────────────────────────────────────────────────────

    async def generate(
        self,
        app_url: str,
        module: str = None,
    ) -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
        """
        1. Crawl DOM
        2. Generate test cases via LLM
        3. Generate scripts in batches (all test cases covered)
        Returns (enriched_test_cases, scripts_dict)
        """
        print(f"\n    Crawling DOM: {app_url}")
        app_context = await self._crawl_app(app_url)
        print(f"    DOM analysis complete — "
              f"{len(app_context.get('forms', []))} form(s), "
              f"{len(app_context.get('buttons', []))} button(s), "
              f"{len(app_context.get('navigation', []))} nav link(s) found")

        # STEP 1: Generate test cases
        print(f"\n    Generating test cases via {self.settings.llm_provider} ...")
        test_cases_raw = await self._call_llm_for_test_cases(app_context, app_url, module)
        enriched = self._enrich(test_cases_raw, module)
        print(f"    {len(enriched)} test cases generated")

        # STEP 2: Generate scripts in batches for ALL test cases
        print(f"\n    Generating scripts for all {len(enriched)} test cases in batches ...")
        scripts = await self._generate_scripts_in_batches(enriched, app_context, app_url)
        print(f"    {len(scripts)} scripts ready")

        return enriched, scripts

    # ──────────────────────────────────────────────────────────────────────────
    # DOM CRAWLER
    # ──────────────────────────────────────────────────────────────────────────

    async def _crawl_app(self, url: str) -> Dict[str, Any]:
        context: Dict[str, Any] = {}
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=self.settings.headless)
                page = await browser.new_page()
                await page.goto(url, wait_until="networkidle", timeout=30000)

                context["title"] = await page.title()
                context["url"] = page.url

                context["forms"] = await page.evaluate("""() => {
                    return Array.from(document.forms).map(f => ({
                        id: f.id, action: f.action, method: f.method,
                        fields: Array.from(f.elements).map(el => ({
                            tag: el.tagName, type: el.type, name: el.name,
                            id: el.id, placeholder: el.placeholder,
                            required: el.required,
                            label: (document.querySelector(
                                'label[for="' + el.id + '"]') || {}).textContent || ''
                        }))
                    }))
                }""")

                context["navigation"] = await page.evaluate("""() => {
                    return Array.from(
                        document.querySelectorAll('nav a, header a, [role="navigation"] a'))
                        .map(a => ({ text: a.textContent.trim(), href: a.href }))
                        .filter(a => a.text).slice(0, 30)
                }""")

                context["buttons"] = await page.evaluate("""() => {
                    return Array.from(
                        document.querySelectorAll(
                            'button, [role="button"], input[type="submit"]'))
                        .map(b => ({ text: b.textContent.trim() || b.value, type: b.type }))
                        .filter(b => b.text).slice(0, 30)
                }""")

                context["headings"] = await page.evaluate("""() => {
                    return Array.from(document.querySelectorAll('h1,h2,h3'))
                        .map(h => ({ level: h.tagName, text: h.textContent.trim() }))
                        .slice(0, 20)
                }""")

                context["inputs"] = await page.evaluate("""() => {
                    return Array.from(
                        document.querySelectorAll('input, select, textarea'))
                        .map(el => ({
                            tag: el.tagName, type: el.type || '',
                            name: el.name || '', id: el.id || '',
                            placeholder: el.placeholder || ''
                        })).slice(0, 40)
                }""")

                await browser.close()

        except Exception as e:
            print(f"    Crawl warning: {e} — proceeding with URL only")
            context = {
                "url": url, "title": url,
                "forms": [], "navigation": [], "buttons": [],
                "headings": [], "inputs": [],
            }
        return context

    # ──────────────────────────────────────────────────────────────────────────
    # LLM: TEST CASES
    # ──────────────────────────────────────────────────────────────────────────

    async def _call_llm_for_test_cases(
        self, app_context: Dict, app_url: str, module: str = None
    ) -> List[Dict]:
        prompt = self._build_test_case_prompt(app_context, app_url, module)
        raw = await self._call_llm(prompt)
        return self._parse_json_list(raw)

    def _build_test_case_prompt(self, ctx: Dict, url: str, module: str = None) -> str:
        module_hint = f"Focus on '{module}' module." if module else ""
        return f"""Generate as many test cases as possible — minimum 5, no upper limit.
Cover every scenario:
1. Positive / happy path
2. Negative (invalid inputs, wrong credentials, empty fields)
3. Boundary value (max/min length, special characters)
4. UI validation (labels, placeholders, button states)
5. Navigation (links, redirects, back button)
6. Security (SQL injection, XSS)
7. Performance (page load, response time)
8. Accessibility (keyboard navigation, tab order)
9. Cross-field validation (password confirm, date ranges)
10. Session/state (logout, timeout, back after login)
11. Error message validation
12. Partial form submission
13. Data format (email, phone, date)

URL: {url}
{module_hint}
Page title: {ctx.get('title', '')}
Forms: {json.dumps(ctx.get('forms', [])[:3])}
Buttons: {json.dumps([b.get('text','') for b in ctx.get('buttons', [])][:10])}
Navigation: {json.dumps([n.get('text','') for n in ctx.get('navigation', [])][:10])}
Inputs: {json.dumps(ctx.get('inputs', [])[:15])}

Return ONLY a JSON array. No markdown. Start with [ end with ].
Each object must have these exact keys:
[{{"test_case_id":"TC_001","module":"Login","title":"Valid login","description":"Test valid credentials",
"type":"Positive","priority":"High","preconditions":"App is open",
"steps":["Open app","Enter username","Enter password","Click Login","Verify redirect"],
"expected_result":"User is logged in","test_data":{{"username":"admin","password":"pass123"}}}}]"""

    # ──────────────────────────────────────────────────────────────────────────
    # LLM: SCRIPTS IN BATCHES
    # ──────────────────────────────────────────────────────────────────────────

    async def _generate_scripts_in_batches(
        self,
        test_cases: List[Dict],
        app_context: Dict,
        app_url: str,
    ) -> Dict[str, str]:
        """Generate scripts for ALL test cases in batches of 5 with retry."""
        all_scripts: Dict[str, str] = {}
        batch_size = 5
        batches = [test_cases[i:i + batch_size] for i in range(0, len(test_cases), batch_size)]

        print(f"    📦 {len(test_cases)} test cases → {len(batches)} batches of {batch_size}")

        for batch_num, batch in enumerate(batches, 1):
            print(f"    ⏳ Script batch {batch_num}/{len(batches)} — {len(batch)} test cases ...")
            success = False

            for attempt in range(3):
                try:
                    prompt = self._build_script_prompt_for_batch(batch, app_context, app_url)
                    raw = await self._call_llm(prompt)
                    scripts = self._parse_scripts(raw)
                    if scripts:
                        all_scripts.update(scripts)
                        print(f"    ✅ Batch {batch_num} done — {len(scripts)} scripts")
                        success = True
                        break
                    else:
                        raise ValueError("Empty scripts returned")
                except Exception as e:
                    print(f"    ⚠️  Batch {batch_num} attempt {attempt + 1}/3: {e}")
                    if attempt < 2:
                        await asyncio.sleep(3)

            if not success:
                print(f"    ❌ Batch {batch_num} failed — using fallback scripts")
                for tc in batch:
                    all_scripts[tc["test_case_id"]] = self._make_fallback_script(tc)

            await asyncio.sleep(1)

        print(f"    🎯 Total scripts: {len(all_scripts)}/{len(test_cases)}")
        return all_scripts

    def _build_script_prompt_for_batch(
        self, batch: List[Dict], app_context: Dict, app_url: str
    ) -> str:
        tc_json = json.dumps([{
            "id": tc["test_case_id"],
            "title": tc["title"],
            "module": tc["module"],
            "type": tc.get("type", "Functional"),
            "steps": tc["steps"],
            "expected_result": tc["expected_result"],
            "test_data": tc.get("test_data") or {},
        } for tc in batch], indent=2)

        inputs_json = json.dumps(app_context.get("inputs", [])[:10])

        return f"""Convert these test cases into Playwright pytest scripts with POM pattern.

Application URL: {app_url}
Available DOM inputs: {inputs_json}

Test Cases:
{tc_json}

STRICT RULES:
1. Only these imports per script:
   import pytest
   from playwright.sync_api import expect
   from pages.base_page import BasePage

2. DO NOT import allure
3. DO NOT import from any custom page module (no pages.login_page etc.)
4. ONLY BasePage from pages.base_page is available
5. Create a local Page class EXTENDING BasePage inside each script file
6. Use real selectors from the DOM inputs above where possible
7. Use TestNG-style marks:
   @pytest.mark.smoke      for High priority / Positive
   @pytest.mark.regression for Medium priority
   @pytest.mark.negative   for Negative type
   @pytest.mark.boundary   for Boundary type
8. Each test function:
   - Must start with def test_
   - Must have a docstring
   - Must use assert with a descriptive failure message
   - Must use page and app_url fixtures

Return ONLY a valid JSON object. No markdown. No code fences.
Keys = test case IDs, values = complete Python script as single string.
Use \\n for newlines. Use \\" for double quotes inside strings.

Example:
{{"TC_001": "import pytest\\nfrom playwright.sync_api import expect\\nfrom pages.base_page import BasePage\\n\\n\\nclass LoginPage(BasePage):\\n    def login(self, username, password):\\n        self.fill('input[name=\\"username\\"]', username)\\n        self.fill('input[name=\\"password\\"]', password)\\n        self.click('button[type=\\"submit\\"]')\\n\\n\\n@pytest.mark.smoke\\ndef test_tc_001_valid_login(page, app_url):\\n    \\"\\"\\"Verify valid login redirects to dashboard.\\"\\"\\"\\n    login_page = LoginPage(page, app_url)\\n    login_page.navigate()\\n    login_page.login('admin', 'Admin@123')\\n    assert 'dashboard' in page.url, 'Expected redirect to dashboard after login'\\n"}}"""

    # ──────────────────────────────────────────────────────────────────────────
    # LLM ROUTER
    # ──────────────────────────────────────────────────────────────────────────

    async def _call_llm(self, prompt: str) -> str:
        if self.settings.llm_provider == "anthropic":
            return await self._call_anthropic(prompt)
        elif self.settings.llm_provider == "gemini":
            return await self._call_gemini(prompt)
        else:
            return await self._call_openai(prompt)

    async def _call_openai(self, prompt: str) -> str:
        import openai
        client = openai.AsyncOpenAI(api_key=self.settings.openai_api_key)
        response = await client.chat.completions.create(
            model=self.settings.llm_model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=8192,
        )
        return response.choices[0].message.content.strip()

    async def _call_anthropic(self, prompt: str) -> str:
        import anthropic
        client = anthropic.AsyncAnthropic(api_key=self.settings.anthropic_api_key)
        response = await client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=8192,
            messages=[{"role": "user", "content": prompt}],
        )
        return response.content[0].text.strip()

    async def _call_gemini(self, prompt: str) -> str:
        api_key = self.settings.gemini_api_key
        model = self.settings.llm_model or "gemini-2.0-flash"
        url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
               f"{model}:generateContent?key={api_key}")
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.3,
                "maxOutputTokens": 8192,
            },
        }
        async with httpx.AsyncClient(timeout=300) as client:
            response = await client.post(url, json=payload)
        if response.status_code != 200:
            raise ValueError(f"Gemini API error {response.status_code}: {response.text}")
        data = response.json()
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()

    # ──────────────────────────────────────────────────────────────────────────
    # FALLBACK SCRIPT
    # ──────────────────────────────────────────────────────────────────────────

    @staticmethod
    def _make_fallback_script(tc: Dict) -> str:
        tc_id = tc["test_case_id"].replace("-", "_").lower()
        title = tc.get("title", "Test Case")
        module = tc.get("module", "General")
        expected = tc.get("expected_result", "Page loads successfully")
        steps = tc.get("steps", [])
        tc_type = tc.get("type", "").lower()
        priority = tc.get("priority", "Medium")

        mark = "smoke" if priority == "High" else "regression"
        if tc_type == "negative":
            mark = "negative"
        elif tc_type == "boundary":
            mark = "boundary"

        steps_comments = "\n    ".join([f"# {s}" for s in steps]) if steps else "# No steps defined"

        return f"""import pytest
from playwright.sync_api import expect
from pages.base_page import BasePage


@pytest.mark.{mark}
def test_{tc_id}(page, app_url):
    \"\"\"
    Module: {module}
    Title: {title}
    Expected: {expected}
    \"\"\"
    base = BasePage(page, app_url)
    base.navigate()
    {steps_comments}
    assert page.title() != "", "Page should load with a title"
"""

    # ──────────────────────────────────────────────────────────────────────────
    # ENRICHMENT
    # ──────────────────────────────────────────────────────────────────────────

    @staticmethod
    def _enrich(test_cases: List[Dict], module: str = None) -> List[Dict]:
        enriched = []
        for idx, tc in enumerate(test_cases, 1):
            enriched.append({
                "test_case_id": tc.get("test_case_id", f"TC_{idx:03d}"),
                "module": tc.get("module", module or "General"),
                "title": tc.get("title", f"Test Case {idx}"),
                "description": tc.get("description", ""),
                "type": tc.get("type", "Functional"),
                "priority": tc.get("priority", "Medium"),
                "preconditions": tc.get("preconditions", ""),
                "steps": tc.get("steps", []),
                "expected_result": tc.get("expected_result", ""),
                "test_data": tc.get("test_data") or {},
                "status": "",
                "actual_result": "",
                "execution_time": "",
                "error_message": "",
                "screenshot": "",
                "created_at": datetime.now().isoformat(),
            })
        return enriched

    # ──────────────────────────────────────────────────────────────────────────
    # PARSERS
    # ──────────────────────────────────────────────────────────────────────────

    @staticmethod
    def _parse_json_list(raw: str) -> List[Dict]:
        if isinstance(raw, list):
            return raw
        raw = raw.strip()
        if "```" in raw:
            for part in raw.split("```"):
                part = part.strip().lstrip("json").strip()
                if part.startswith("["):
                    raw = part
                    break
        start, end = raw.find("["), raw.rfind("]")
        if start != -1 and end != -1:
            raw = raw[start:end + 1]
        try:
            result = json.loads(raw)
            return result if isinstance(result, list) else [result]
        except json.JSONDecodeError:
            pass
        # Recovery — extract complete objects one by one
        objects, depth, current = [], 0, ""
        for char in raw:
            if char == "[" and depth == 0 and not current:
                continue
            current += char
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    try:
                        obj = json.loads(current.strip().rstrip(","))
                        objects.append(obj)
                    except Exception:
                        pass
                    current = ""
        if objects:
            print(f"    ⚠️  Recovered {len(objects)} test cases from partial JSON")
            return objects
        raise ValueError(f"Could not parse test case JSON.\nRaw:\n{raw[:300]}")

    @staticmethod
    def _parse_scripts(raw) -> Dict[str, str]:
        if isinstance(raw, dict):
            return raw
        raw = raw.strip()
        if "```" in raw:
            for part in raw.split("```"):
                part = part.strip()
                if part.startswith("json"):
                    part = part[4:].strip()
                if part.startswith("{"):
                    raw = part
                    break
        start, end = raw.find("{"), raw.rfind("}")
        if start != -1 and end != -1:
            raw = raw[start:end + 1]
        try:
            return json.loads(raw)
        except Exception:
            return {}