"""`demo clean`: back to a clean state before recording, without touching what's committed."""

import subprocess

from compass import cli

STATE = [".nao-app/chat.sqlite", "inspect/20261201T164349Z-0001.json", "nao/databases/schema=main/columns.md",
         "nao/.meta/sync.json", "nao/tests/outputs/run.json", "nao/tests/_run/q.yml"]
RESULTS = "benchmark-results/ch2/working/results_20261201.json"
COMMITTED = ["nao/nao_config.yaml", "nao/tests/working/lookup_policy_count_2025.yml", "README.md"]


def make_repo(tmp_path):
    repo = tmp_path / "repo"
    for name in [*STATE, RESULTS, *COMMITTED]:
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(name)
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "add", *COMMITTED], check=True)
    return repo


def test_clean_removes_nao_chat_and_inspector_state_and_keeps_the_benchmark_results(tmp_path, capsys):
    repo = make_repo(tmp_path)

    assert cli.main(["clean", "--repo", str(repo)]) == 0

    assert not any((repo / name).exists() for name in STATE)
    assert all((repo / name).exists() for name in [RESULTS, *COMMITTED])
    out = capsys.readouterr().out
    assert ".nao-app" in out and "benchmark-results" in out  # says what went, and what stayed


def test_clean_results_also_removes_the_benchmark_results(tmp_path):
    repo = make_repo(tmp_path)

    assert cli.main(["clean", "--results", "--repo", str(repo)]) == 0

    assert not (repo / RESULTS).exists()
    assert all((repo / name).exists() for name in COMMITTED)


def test_clean_lists_files_the_agent_left_in_the_nao_project_but_keeps_them(tmp_path, capsys):
    repo = make_repo(tmp_path)
    (repo / "nao" / "my_rules.md").write_text("an experiment, or your own context work")

    assert cli.main(["clean", "--repo", str(repo)]) == 0

    assert (repo / "nao" / "my_rules.md").exists()
    assert "nao/my_rules.md" in capsys.readouterr().out
