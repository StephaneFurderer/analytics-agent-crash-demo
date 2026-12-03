"""The Analytics agent's nao project, as committed (Chapter 2: synced table metadata only)."""

import re
import shutil
import subprocess

import duckdb
import pytest
from nao_core.config import NaoConfig

from compass import agent, cli, keys, metrics, warehouse

from conftest import BOOKINGS, DESTINATIONS, POLICIES


def committed_project_files():
    """Paths (relative to the nao project) of the files git tracks in it."""
    out = subprocess.run(
        ["git", "ls-files", "--", "."], cwd=agent.PROJECT_DIR, capture_output=True, text=True, check=True
    ).stdout
    return sorted(out.split())


def manual_body(text):
    """A nao Markdown file without its front matter."""
    return text.split("---", 2)[2].strip() if text.startswith("---") else text.strip()


def test_sync_writes_only_table_metadata_for_the_raw_schema(tmp_path):
    project = tmp_path / "nao"
    for name in committed_project_files():
        (project / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(agent.PROJECT_DIR / name, project / name)
    path = warehouse.write(tmp_path / "warehouse" / "compass.duckdb",
                           destinations=DESTINATIONS, bookings=BOOKINGS, policies=POLICIES)
    with duckdb.connect(str(path)) as con:
        metrics.apply(con)  # what `demo reset` writes from Chapter 5 on (ADR 0005)
    config_before = (project / "nao_config.yaml").read_text()

    agent.sync(project)

    tables = project / "databases" / "type=duckdb" / "database=compass" / "schema=main"
    # Every base table, and the Metric layer's metric_* views and tables.
    synced = {p.name for p in tables.iterdir()}
    assert {f"table={t}" for t in warehouse.TABLES} <= synced
    assert {"table=metric_policies", "table=metric_experience", "table=metric_definitions"} <= synced
    for table in tables.iterdir():
        assert sorted(p.name for p in table.iterdir()) == ["annotations.md", "columns.md", "preview.md"]
        assert manual_body((table / "annotations.md").read_text()) == ""
        assert "_No description available._" in (table / "columns.md").read_text()
    # Sync adds only its metadata: the committed context (Rules, glossary, Skill) is left as it was.
    assert sorted(p.name for p in project.iterdir()) == sorted(
        {".meta", "databases", *(name.split("/")[0] for name in committed_project_files())}
    )
    for name in committed_project_files():
        assert (project / name).read_bytes() == (agent.PROJECT_DIR / name).read_bytes(), name
    assert (project / "nao_config.yaml").read_text() == config_before

DUMMY_KEY = "sk-ant-dummy-for-tests"


@pytest.mark.parametrize("route", [
    keys.Route("anthropic", DUMMY_KEY, "shell"),
    keys.Route("openrouter", "sk-or-dummy-for-tests", "Infisical"),
], ids=["anthropic", "openrouter"])
def test_the_project_config_loads_with_the_route_the_key_opens(route):
    config = NaoConfig.load(agent.PROJECT_DIR, extra_env=route.nao_env(), process_env=False)

    [database] = config.databases
    assert database.type == "duckdb"
    assert (agent.PROJECT_DIR / database.path).resolve() == agent.WAREHOUSE.resolve()
    [provider] = config.llm.providers
    # Literal provider and model: nao's server reads them raw. Only the key and base URL follow the route.
    assert provider.provider == "anthropic"
    assert provider.api_key == route.api_key
    assert provider.base_url == route.nao_env()["COMPASS_LLM_BASE_URL"]
    assert [m.id for m in provider.models] == ["claude-opus-5-5"]
    # From Chapter 5 the agent sees the Metric layer: nothing is excluded.
    assert not database.exclude
    # The benchmark asks each question 3 times, with the agent's model.
    assert config.test.k == 3
    assert config.test.models == ["anthropic:claude-opus-5-5"]


def test_the_committed_context_is_the_config_the_rules_the_skill_and_the_glossary():
    # Chapter 5: the Business glossary lives in the nao project (its only copy), pointed to from RULES.md; the
    # table metadata still comes from sync. The benchmark's questions (tests/) are hidden by .naoignore.
    context = [name for name in committed_project_files() if not name.startswith("tests/")]
    assert context == [".naoignore", "RULES.md", "agent/skills/loss-ratio-analysis.md", "docs/glossary.md",
                       "nao_config.yaml"]
    assert "docs/glossary.md" in (agent.PROJECT_DIR / "RULES.md").read_text()


def test_demo_chat_keeps_claude_the_only_model_whatever_keys_the_shell_holds():
    # nao registers a provider for any key in the environment (OPENAI_API_KEY...) and makes it the default model,
    # bypassing the inspector. Every kind but the configured one is disabled.
    disabled = agent.claude_only_env()["DISABLED_PROVIDERS"].split(",")
    config = NaoConfig.load(agent.PROJECT_DIR, extra_env=keys.Route("anthropic", DUMMY_KEY, "shell").nao_env(),
                            process_env=False)
    assert [p.provider for p in config.llm.providers] == [agent.CONFIGURED_PROVIDER]
    assert agent.CONFIGURED_PROVIDER not in disabled
    assert sorted([*disabled, agent.CONFIGURED_PROVIDER]) == sorted(agent.NAO_PROVIDERS)
    assert {"openai", "google", "bedrock", "openrouter", "nao"} <= set(disabled)


def test_no_api_key_is_committed():
    tracked = subprocess.run(
        ["git", "ls-files", "-z"], cwd=agent.REPO_ROOT, capture_output=True, text=True, check=True
    ).stdout.split("\0")
    key = re.compile(r"sk-(ant|or)-[A-Za-z0-9_-]{20,}")
    offenders = [
        name for name in tracked
        if name and (agent.REPO_ROOT / name).is_file()
        and key.search((agent.REPO_ROOT / name).read_bytes().decode("utf-8", "ignore"))
    ]
    assert offenders == []


def test_demo_chat_asks_for_the_api_key_when_it_is_missing(monkeypatch, capsys):
    monkeypatch.delenv(agent.API_KEY_ENV, raising=False)

    assert cli.main(["chat"]) == 1
    err = capsys.readouterr().err
    # The program says what to do: a key in the shell or .env, and where to read more.
    assert agent.API_KEY_ENV in err and ".env" in err and "README" in err


def test_chat_asks_for_a_reset_when_there_is_no_warehouse(tmp_path, monkeypatch):
    monkeypatch.setenv(agent.API_KEY_ENV, DUMMY_KEY)
    project = tmp_path / "nao"
    project.mkdir()
    shutil.copy(agent.PROJECT_DIR / "nao_config.yaml", project)

    with pytest.raises(agent.NotReady, match="demo reset"):
        agent.chat(project)


def test_nao_chat_keeps_its_app_database_outside_the_agents_project(tmp_path):
    # nao's default app database sits in the virtualenv and admits only its first user ever to the project.
    env = agent.app_db_env(tmp_path / "app" / "chat.sqlite")

    assert env == {"DB_URI": f"sqlite:{(tmp_path / 'app' / 'chat.sqlite').resolve()}"}
    assert (tmp_path / "app").is_dir()
    assert not agent.CHAT_DB.resolve().is_relative_to(agent.PROJECT_DIR.resolve())


def test_nao_chat_sign_in_also_accepts_the_page_at_127_0_0_1(monkeypatch):
    # nao trusts only http://localhost:<port>; a page opened at 127.0.0.1 failed sign-up with "Invalid origin".
    monkeypatch.delenv("BETTER_AUTH_TRUSTED_ORIGINS", raising=False)
    assert agent.trusted_origins_env(5005) == {"BETTER_AUTH_TRUSTED_ORIGINS": "http://127.0.0.1:5005"}

    monkeypatch.setenv("BETTER_AUTH_TRUSTED_ORIGINS", "https://chat.example.test")
    assert agent.trusted_origins_env(5005) == {
        "BETTER_AUTH_TRUSTED_ORIGINS": "https://chat.example.test,http://127.0.0.1:5005"}


def test_demo_chat_starts_nao_with_127_0_0_1_trusted(monkeypatch, tmp_path):
    monkeypatch.setenv(agent.API_KEY_ENV, DUMMY_KEY)
    monkeypatch.delenv("BETTER_AUTH_TRUSTED_ORIGINS", raising=False)
    monkeypatch.delenv("SERVER_PORT", raising=False)
    monkeypatch.setattr(agent, "warehouse_path", lambda project: tmp_path)
    monkeypatch.setattr(agent, "sync", lambda project: None)
    started = {}
    monkeypatch.setattr(agent, "nao", lambda *args, **kw: started.update(args=args, env=kw["env"]) or 0)

    assert agent.chat() == 0
    assert started["args"] == ("chat",)
    assert started["env"]["BETTER_AUTH_TRUSTED_ORIGINS"] == "http://127.0.0.1:5005"
    assert started["env"]["DISABLED_PROVIDERS"] == agent.claude_only_env()["DISABLED_PROVIDERS"]


def test_demo_sync_asks_for_a_reset_when_there_is_no_warehouse(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(agent, "warehouse_path", lambda: tmp_path / "missing.duckdb")
    monkeypatch.setattr(agent, "sync", lambda: pytest.fail("synced without a warehouse"))

    assert cli.main(["sync"]) == 1
    assert "demo reset" in capsys.readouterr().err
