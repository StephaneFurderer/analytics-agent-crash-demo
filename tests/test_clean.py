"""`demo clean`: back to a clean state before recording, without touching what's committed."""

import subprocess

from compass import cli

STATE = [".nao-app/chat.sqlite", "nao/databases/schema=main/columns.md", "nao/.meta/sync.json"]
PAGES = "inspect/ch2-nao-setup/what-is-the-volume-of-bookings.html"
COMMITTED = ["nao/nao_config.yaml", "nao/RULES.md", "nao/docs/glossary.md", "nao/agent/skills/loss-ratio-analysis.md",
             "nao/tests/working/lookup_policy_count_2025.yml", "README.md"]
BENCHMARK_STATE = ["nao/tests/outputs/results_20261202.json", "nao/tests/_run/working/q.yml"]
RESULTS = "benchmark-results/ch3/working/results_20261202.json"


def make_repo(tmp_path):
    repo = tmp_path / "repo"
    for name in [*STATE, *BENCHMARK_STATE, RESULTS, PAGES, *COMMITTED]:
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(name)
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "add", *COMMITTED], check=True)
    return repo


def test_clean_removes_nao_and_chat_state_and_keeps_the_inspector_pages(tmp_path, capsys):
    repo = make_repo(tmp_path)

    assert cli.main(["clean", "--repo", str(repo)]) == 0

    assert not any((repo / name).exists() for name in STATE)
    # The pages are what a later Chapter compares against.
    assert all((repo / name).exists() for name in [PAGES, *COMMITTED])
    out = capsys.readouterr().out
    assert ".nao-app" in out and "Kept inspect/" in out  # says what went, and what stayed


def test_clean_lists_files_the_agent_left_in_the_nao_project_but_keeps_them(tmp_path, capsys):
    repo = make_repo(tmp_path)
    (repo / "nao" / "my_rules.md").write_text("an experiment, or your own context work")

    assert cli.main(["clean", "--repo", str(repo)]) == 0

    assert (repo / "nao" / "my_rules.md").exists()
    assert "nao/my_rules.md" in capsys.readouterr().out


def test_clean_removes_the_benchmark_scratch_but_keeps_the_archived_runs(tmp_path, capsys):
    repo = make_repo(tmp_path)

    assert cli.main(["clean", "--repo", str(repo)]) == 0

    assert not any((repo / name).exists() for name in BENCHMARK_STATE)
    # The archived runs are the Accuracy matrix's columns: one per Chapter.
    assert (repo / RESULTS).exists()
    assert "--results" in capsys.readouterr().out


def test_clean_results_also_removes_the_archived_runs(tmp_path):
    repo = make_repo(tmp_path)

    assert cli.main(["clean", "--results", "--repo", str(repo)]) == 0

    assert not (repo / RESULTS).exists()
    assert all((repo / name).exists() for name in COMMITTED)
