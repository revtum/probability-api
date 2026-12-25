"""Tests for the background update. Nothing here touches Windows, Docker or the internet."""

from pathlib import Path
from xml.etree import ElementTree

import pytest

from scripts import auto_update


@pytest.fixture
def log(tmp_path, monkeypatch):
    path = tmp_path / "logs" / "update.log"
    monkeypatch.setattr(auto_update, "LOG_PATH", path)
    return path


@pytest.fixture
def commands(monkeypatch):
    """Records commands instead of running them. Docker isn't running at first."""
    seen = []

    def run(*command, quiet=False):
        seen.append(command)
        return 1 if command == ("docker", "info") else 0

    monkeypatch.setattr(auto_update, "_run", run)
    # The real one would read the real database.
    monkeypatch.setattr(auto_update.backup_picks, "main", lambda _: print("picks backed up"))
    return seen


def test_starts_docker_then_updates(log, commands, monkeypatch):
    def update():
        print("5 games")
        return 0

    monkeypatch.setattr(auto_update.update, "main", update)

    assert auto_update.run_update() == 0
    assert [command[1] for command in commands] == ["info", "desktop", "compose"]
    text = log.read_text(encoding="utf-8")
    assert text.index("picks backed up") < text.index("5 games")
    assert "Finished" in text


def test_problems_are_logged(log, commands, monkeypatch):
    def update():
        raise RuntimeError("no internet")

    monkeypatch.setattr(auto_update.update, "main", update)

    assert auto_update.run_update() == 1
    text = log.read_text(encoding="utf-8")
    assert "no internet" in text
    assert "FAILED" in text


def test_a_failed_backup_is_a_problem_but_the_update_still_runs(log, commands, monkeypatch):
    def back_up(_):
        raise OSError("disk full")

    monkeypatch.setattr(auto_update.backup_picks, "main", back_up)
    monkeypatch.setattr(auto_update.update, "main", lambda: print("5 games") or 0)

    assert auto_update.run_update() == 1
    text = log.read_text(encoding="utf-8")
    assert "disk full" in text
    assert "5 games" in text


def test_a_large_log_starts_again(log, commands, monkeypatch):
    monkeypatch.setattr(auto_update.update, "main", lambda: 0)
    monkeypatch.setattr(auto_update, "LARGEST_LOG", 10)
    log.parent.mkdir()
    log.write_text("old text " * 5)

    auto_update.run_update()

    assert "old text" not in log.read_text(encoding="utf-8")


def test_the_task_is_valid_with_unusual_folder_names():
    xml = auto_update.task_xml(Path("C:/Cats & dogs"))
    tree = ElementTree.fromstring(xml.encode("utf-16"))

    texts = [item.text for item in tree.iter() if item.text]
    assert str(Path("C:/Cats & dogs")) in texts
    assert sum("T10:00" in text or "T17:00" in text for text in texts) == 2
