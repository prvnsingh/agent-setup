"""Talk to the local llama-server; start it on demand and stop it afterwards if we started it."""

import os
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

import httpx
from openai import OpenAI

BASE_URL = os.environ.get("LLM_BASE_URL", "http://127.0.0.1:8080")
MODEL = os.environ.get("LLM_MODEL", "qwen3.6-35b-a3b")
KEY_FILE = Path(os.environ.get("LLM_KEY_FILE", "~/.config/llm/api-key")).expanduser()
SERVE = Path(__file__).resolve().parents[2] / "bin" / "llm-serve"
LOG = Path("~/.local/state/daily/llm-serve.log").expanduser()


def _healthy() -> bool:
    try:
        return httpx.get(f"{BASE_URL}/health", timeout=2).status_code == 200
    except httpx.HTTPError:
        return False


@contextmanager
def local_llm(start_timeout: int = 240):
    """Yield an OpenAI client for the local server, starting llm-serve if it is not already up."""
    proc = None
    if not _healthy():
        LOG.parent.mkdir(parents=True, exist_ok=True)
        env = {**os.environ, "PATH": f"{Path.home()}/.local/bin:{os.environ.get('PATH', '')}"}
        proc = subprocess.Popen([str(SERVE)], stdout=LOG.open("w"), stderr=subprocess.STDOUT,
                                env=env, start_new_session=True)
        deadline = time.monotonic() + start_timeout
        while not _healthy():
            if proc.poll() is not None:
                raise RuntimeError(f"llm-serve exited with {proc.returncode}; see {LOG}")
            if time.monotonic() > deadline:
                proc.terminate()
                raise TimeoutError(f"llm-serve not healthy after {start_timeout}s; see {LOG}")
            time.sleep(2)
    try:
        yield OpenAI(base_url=f"{BASE_URL}/v1", api_key=KEY_FILE.read_text().strip(), timeout=900)
    finally:
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                proc.kill()


def complete(client: OpenAI, system: str, user: str, max_tokens: int = 2000) -> str:
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        max_tokens=max_tokens,
        temperature=0.6,
        # Briefs are summarisation, not reasoning-heavy: skip thinking for speed.
        extra_body={"chat_template_kwargs": {"enable_thinking": False}},
    )
    return resp.choices[0].message.content.strip()
