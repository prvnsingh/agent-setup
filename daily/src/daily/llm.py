"""Access to the local OpenAI-compatible LLM server (llama.cpp ``llama-server``).

The server is started on demand when it isn't already running, and stopped again afterwards if
this process started it. Settings come from environment variables:

* ``LLM_BASE_URL``: server URL (default ``http://127.0.0.1:8080``)
* ``LLM_MODEL``: model id served by the router (default ``qwen3.6-35b-a3b``)
* ``LLM_KEY_FILE``: file holding the API key (default ``~/.config/llm/api-key``)
* ``LLM_SERVE_CMD``: command that starts the server (default: the repo's ``bin/llm-serve``,
  or ``llm-serve`` on ``PATH``)
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import httpx
from openai import OpenAI

BASE_URL = os.environ.get("LLM_BASE_URL", "http://127.0.0.1:8080")
MODEL = os.environ.get("LLM_MODEL", "qwen3.6-35b-a3b")
KEY_FILE = Path(os.environ.get("LLM_KEY_FILE", "~/.config/llm/api-key")).expanduser()
LOG = Path("~/.local/state/daily/llm-serve.log").expanduser()
REQUEST_TIMEOUT_S = 900  # a long brief on a cold, partly CPU-offloaded model can take minutes


def serve_command() -> list[str]:
    """Return the command that starts the LLM server.

    Raises:
        FileNotFoundError: If no server command can be found.
    """
    if cmd := os.environ.get("LLM_SERVE_CMD"):
        return cmd.split()
    repo_script = Path(__file__).resolve().parents[3] / "bin" / "llm-serve"
    if repo_script.exists():
        return [str(repo_script)]
    if found := shutil.which("llm-serve"):
        return [found]
    raise FileNotFoundError("cannot find llm-serve; set LLM_SERVE_CMD")


def healthy(base_url: str = BASE_URL) -> bool:
    """Return True if the server answers its ``/health`` endpoint with HTTP 200."""
    try:
        return httpx.get(f"{base_url}/health", timeout=2).status_code == 200
    except httpx.HTTPError:
        return False


@contextmanager
def local_llm(start_timeout: int = 240) -> Iterator[OpenAI]:
    """Yield an OpenAI client for the local server, starting the server if needed.

    Args:
        start_timeout: Seconds to wait for a freshly started server to become healthy.

    Yields:
        A client pointed at ``LLM_BASE_URL`` and authenticated with the key in ``LLM_KEY_FILE``.

    Raises:
        RuntimeError: If the server process exits during start-up.
        TimeoutError: If the server isn't healthy within ``start_timeout`` seconds.
    """
    proc = None
    if not healthy():
        LOG.parent.mkdir(parents=True, exist_ok=True)
        env = {**os.environ, "PATH": f"{Path.home()}/.local/bin:{os.environ.get('PATH', '')}"}
        with LOG.open("w") as log:
            proc = subprocess.Popen(
                serve_command(), stdout=log, stderr=subprocess.STDOUT, env=env, start_new_session=True
            )
        deadline = time.monotonic() + start_timeout
        while not healthy():
            if proc.poll() is not None:
                raise RuntimeError(f"llm-serve exited with {proc.returncode}; see {LOG}")
            if time.monotonic() > deadline:
                proc.terminate()
                raise TimeoutError(f"llm-serve not healthy after {start_timeout}s; see {LOG}")
            time.sleep(2)
    try:
        yield OpenAI(base_url=f"{BASE_URL}/v1", api_key=KEY_FILE.read_text().strip(), timeout=REQUEST_TIMEOUT_S)
    finally:
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                proc.kill()


def complete(client: OpenAI, system: str, user: str, max_tokens: int = 2000) -> str:
    """Run one chat completion with thinking disabled and return the text.

    Briefs are summarisation rather than reasoning, so the model's thinking mode is turned off
    for speed.

    Args:
        client: Client from :func:`local_llm`.
        system: System prompt.
        user: User message (the synced data).
        max_tokens: Generation limit.

    Returns:
        The model's reply with surrounding whitespace removed.
    """
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        max_tokens=max_tokens,
        temperature=0.6,
        extra_body={"chat_template_kwargs": {"enable_thinking": False}},
    )
    return (resp.choices[0].message.content or "").strip()
