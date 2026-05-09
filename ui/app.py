"""
AutoAgent Web UI — FastAPI + WebSocket
Run:  uvicorn ui.app:app --reload  (from project root)
  or: python -m ui.app
"""

import asyncio
import json
import sys
import os
from pathlib import Path
from typing import Optional, Set
from datetime import datetime

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT_DIR))

app = FastAPI(title="AutoAgent UI", version="1.0.0")

# ── Static files ──────────────────────────────────────────────────────────────
STATIC_DIR = Path(__file__).parent / "static"
STATIC_DIR.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


# ── State ─────────────────────────────────────────────────────────────────────
class AppState:
    def __init__(self):
        self.is_running = False
        self.clients: Set[WebSocket] = set()
        self.last_results: Optional[dict] = None
        self.current_task: Optional[asyncio.Task] = None

state = AppState()


# ── WebSocket broadcast ───────────────────────────────────────────────────────
async def broadcast(message: dict):
    dead: Set[WebSocket] = set()
    payload = json.dumps(message)
    for ws in state.clients:
        try:
            await ws.send_text(payload)
        except Exception:
            dead.add(ws)
    state.clients -= dead


# ── Stdout capture ────────────────────────────────────────────────────────────
class _PipelineCapture:
    """Redirect sys.stdout so pipeline print() calls reach the WebSocket."""

    def __init__(self, original):
        self._orig = original

    def write(self, text: str):
        self._orig.write(text)
        stripped = text.rstrip()
        if stripped:
            try:
                loop = asyncio.get_running_loop()
                loop.create_task(broadcast({"type": "log", "text": stripped}))
            except RuntimeError:
                pass

    def flush(self):
        self._orig.flush()

    def isatty(self):
        return False


# ── Pipeline runner ───────────────────────────────────────────────────────────
class RunRequest(BaseModel):
    url: str
    module: Optional[str] = None
    email: Optional[str] = None
    mode: str = "v2"          # "v2" | "v3"
    build: bool = False
    run_tests: bool = True
    suite: str = "all"
    clean: bool = False


async def _run_pipeline(req: RunRequest):
    from main import run_v2_pipeline, run_v3_pipeline

    orig = sys.stdout
    sys.stdout = _PipelineCapture(orig)
    try:
        await broadcast({"type": "status", "running": True})

        if req.mode == "v3":
            results = await run_v3_pipeline(
                app_url=req.url,
                build=req.build,
                run_tests=req.run_tests,
                suite=req.suite,
                email_to=req.email or None,
                clean=req.clean,
            )
        else:
            results = await run_v2_pipeline(
                app_url=req.url,
                module=req.module or None,
                email_to=req.email or None,
                clean=req.clean,
            )

        state.last_results = results
        await broadcast({"type": "done", "results": results or {}})

    except SystemExit:
        await broadcast({"type": "error", "text": "Pipeline exited early — check logs above."})
    except Exception as exc:
        await broadcast({"type": "error", "text": str(exc)})
    finally:
        sys.stdout = orig
        state.is_running = False
        state.current_task = None
        await broadcast({"type": "status", "running": False})


# ── HTTP routes ───────────────────────────────────────────────────────────────
@app.get("/", response_class=HTMLResponse)
async def index():
    html_path = STATIC_DIR / "index.html"
    return HTMLResponse(html_path.read_text(encoding="utf-8"))


@app.post("/api/run")
async def api_run(req: RunRequest):
    if state.is_running:
        return JSONResponse({"error": "A pipeline is already running."}, status_code=409)
    if not req.url:
        return JSONResponse({"error": "URL is required."}, status_code=422)

    state.is_running = True
    state.last_results = None
    state.current_task = asyncio.create_task(_run_pipeline(req))
    return {"message": "Pipeline started."}


@app.post("/api/stop")
async def api_stop():
    if state.current_task and not state.current_task.done():
        state.current_task.cancel()
        state.is_running = False
        await broadcast({"type": "log", "text": "⛔  Pipeline stopped by user."})
        await broadcast({"type": "status", "running": False})
        return {"message": "Stopped."}
    return {"message": "Nothing running."}


@app.get("/api/status")
async def api_status():
    return {
        "running": state.is_running,
        "has_results": state.last_results is not None,
    }


@app.get("/api/results")
async def api_results():
    if state.last_results is None:
        return JSONResponse({"error": "No results yet."}, status_code=404)
    return state.last_results


@app.get("/api/settings")
async def api_settings():
    env_path = ROOT_DIR / ".env"
    settings = {}
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            if "=" in line and not line.startswith("#"):
                k, _, v = line.partition("=")
                # Never expose secrets
                if any(x in k.upper() for x in ("KEY", "PASSWORD", "SECRET", "TOKEN")):
                    settings[k.strip()] = "***"
                else:
                    settings[k.strip()] = v.strip()
    return settings


# ── WebSocket ─────────────────────────────────────────────────────────────────
@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    state.clients.add(ws)
    # Send current status on connect
    await ws.send_text(json.dumps({"type": "status", "running": state.is_running}))
    try:
        while True:
            # Keep connection alive; client sends pings
            await ws.receive_text()
    except WebSocketDisconnect:
        state.clients.discard(ws)


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("ui.app:app", host="0.0.0.0", port=8080, reload=False)
