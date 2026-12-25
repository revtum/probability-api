"""Tests for saving the odds key. The keys are made up."""

import pytest

from scripts.odds_key import clean_key, save_key


def test_the_key_is_saved_without_touching_other_settings(tmp_path):
    file = tmp_path / ".env"
    file.write_text("# Notes\nOTHER=keep=me\nODDS_API_KEY=\nLAST=1\n", encoding="utf-8")

    save_key("a" * 32, file)
    save_key("b" * 32, file)

    assert file.read_text(encoding="utf-8") == (
        f"# Notes\nOTHER=keep=me\nODDS_API_KEY={'b' * 32}\nLAST=1\n"
    )


def test_a_missing_line_is_added(tmp_path):
    file = tmp_path / ".env"
    file.write_text("OTHER=1", encoding="utf-8")

    save_key("a" * 32, file)

    assert file.read_text(encoding="utf-8") == f"OTHER=1\nODDS_API_KEY={'a' * 32}\n"


def test_pasted_keys_are_cleaned_and_checked():
    assert clean_key(f' "{"a1" * 16}" ') == "a1" * 16
    for wrong in ("", "short", "https://the-odds-api.com/#get-access", "two words " * 4):
        with pytest.raises(ValueError):
            clean_key(wrong)
