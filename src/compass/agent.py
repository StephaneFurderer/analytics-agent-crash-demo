"""The Analytics agent: a nao project over the local warehouse.

The nao project lives in `nao/` at the repo root. Its config reads the LLM provider, model and key
from the COMPASS_LLM_* variables of the route `keys.llm_route()` resolves, and points at the default
warehouse file.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from compass import inspector, keys

REPO_ROOT = Path(__file__).resolve().parents[2]
PROJECT_DIR = REPO_ROOT / "nao"
# The warehouse file the nao config points at (relative to PROJECT_DIR in the config).
WAREHOUSE = REPO_ROOT / "warehouse" / "compass.duckdb"
API_KEY_ENV = "ANTHROPIC_API_KEY"  # one of the variables keys.llm_route() reads
# nao's PostHog telemetry is on by default; the demo needs no hosted service but the LLM provider.
NAO_ENV = {"POSTHOG_DISABLED": "true"}
# nao chat's own app database (users, chats). nao's default lives inside the virtualenv and makes only the
# first user ever signed up a member of the project; the demo keeps it in the repo (gitignored) instead,
# outside nao/ so the agent can't read it. Delete the folder to start over.
CHAT_DB = REPO_ROOT / ".nao-app" / "chat.sqlite"
# nao chat's port unless SERVER_PORT says otherwise (nao_core.commands.chat.DEFAULT_SERVER_PORT).
CHAT_PORT = 5005
# The provider kinds nao's chat server knows (LLM_PROVIDERS in nao-core 0.4.9's nao-chat-server). nao registers a
# provider for any of them whose key it finds in the environment (OPENAI_API_KEY, GEMINI_API_KEY, a bare AWS_PROFILE
# for Bedrock...), and the first one registered becomes the default chat model ahead of nao_config.yaml's, with
# nothing printed. Its requests would also bypass the context inspector, which only proxies our provider.
NAO_PROVIDERS = ("nao", "openai", "anthropic", "google", "mistral", "openrouter", "requesty", "ollama", "bedrock",
                 "vertex", "azure", "qwen", "minimax", "moonshot", "meta", "openaiCompatible")
# The provider nao_config.yaml declares. nao takes it from the yaml before the environment, so disabling every
# other kind leaves Claude, through our route, as the only model.
CONFIGURED_PROVIDER = "anthropic"


def app_db_env(path: Path) -> dict[str, str]:
    """The variable pointing nao chat's server at its app database `path` (created on first start)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    return {"DB_URI": f"sqlite:{path.resolve()}"}


def trusted_origins_env(port: int) -> dict[str, str]:
    """Let nao's sign-in also accept the page at http://127.0.0.1:<port>.

    nao trusts only http://localhost:<port>; browsers, editors' terminal links and bookmarks often open
    127.0.0.1 instead, and sign-up then fails with "Invalid origin". Keeps any origins already set.
    """
    extra = os.environ.get("BETTER_AUTH_TRUSTED_ORIGINS", "")
    return {"BETTER_AUTH_TRUSTED_ORIGINS": ",".join(o for o in [extra, f"http://127.0.0.1:{port}"] if o)}


def claude_only_env() -> dict[str, str]:
    """Disable every nao provider but the configured one (nao's DISABLED_PROVIDERS server variable)."""
    return {"DISABLED_PROVIDERS": ",".join(p for p in NAO_PROVIDERS if p != CONFIGURED_PROVIDER)}


def nao(*args: str, project: Path = PROJECT_DIR, check: bool = True, env: dict[str, str] | None = None) -> int:
    """Run the nao CLI from this environment inside a nao project folder (`env` adds variables)."""
    return subprocess.run(
        [str(executable()), *args], cwd=project, env={**os.environ, **NAO_ENV, **(env or {})}, check=check
    ).returncode


def executable() -> Path:
    """The nao CLI installed in this environment."""
    return Path(sys.executable).with_name("nao")


class NotReady(Exception):
    """The agent can't start yet; the message says what to do."""


def llm_route() -> keys.Route:
    """The route to Claude from the first key found (shell, .env, Infisical). Raises NotReady without one."""
    try:
        return keys.llm_route()
    except keys.NoKey as problem:
        raise NotReady(f"{problem}\nSee \"LLM key\" in the README.") from None


def sync(project: Path = PROJECT_DIR) -> None:
    """Regenerate the synced table metadata from the warehouse (no API key needed)."""
    nao("sync", project=project)


def warehouse_path(project: Path = PROJECT_DIR) -> Path:
    """The DuckDB file the project's nao config points at."""
    from nao_core.config import NaoConfig  # heavy import, only when needed

    [database] = NaoConfig.load(project, drop_invalid_optional_sections=True).databases
    return (project / database.path).resolve()


def chat(project: Path = PROJECT_DIR, inspect_port: int | None = None) -> int:
    """Sync the table metadata, then open the nao chat (web UI) on the warehouse.

    With `inspect_port`, nao reaches the model through the context inspector's proxy on that port, which writes
    one page per question into inspect/<chapter tag>/. Blocks until the chat server stops (Ctrl-C).
    Raises NotReady without an LLM key or a warehouse.
    """
    route = llm_route()
    path = warehouse_path(project)
    if not path.exists():
        raise NotReady(f"No warehouse at {path}. Run `uv run demo reset` first.")
    sync(project)
    print(f"Analytics agent: {route.describe()}", flush=True)
    port = int(os.environ.get("SERVER_PORT", CHAT_PORT))
    env = {**route.nao_env(), **app_db_env(CHAT_DB), **trusted_origins_env(port), **claude_only_env()}
    if inspect_port is None:
        return nao("chat", project=project, check=False, env=env)
    try:
        pages = inspector.LOG_DIR / inspector.chapter_folder(REPO_ROOT)
        proxy = inspector.Proxy(env["COMPASS_LLM_BASE_URL"], pages, port=inspect_port)
    except OSError as problem:
        raise NotReady(f"Can't start the context inspector on port {inspect_port} ({problem.strerror}). "
                       "Pick another with --inspect-port.") from None
    with proxy:
        print(f"Context inspector: one page per question in {pages.relative_to(REPO_ROOT)}/, "
              "written as the agent works. Open it in your browser.", flush=True)
        return nao("chat", project=project, check=False, env={**env, "COMPASS_LLM_BASE_URL": proxy.base_url})
