"""Asks for your key from The Odds API, saves it in .env and loads the odds.

Run with: .venv\\Scripts\\python -m scripts.odds_key
"""

import re
import sys
from getpass import getpass
from pathlib import Path

ENV_FILE = Path(__file__).parent.parent / ".env"


def clean_key(text: str) -> str:
    key = text.strip().strip("\"'")
    if not re.fullmatch(r"[A-Za-z0-9]{20,64}", key):
        raise ValueError("That doesn't look like a key. Copy only the key, then try again.")
    return key


def save_key(key: str, file: Path = ENV_FILE) -> None:
    lines = file.read_text(encoding="utf-8").splitlines()
    new_line = f"ODDS_API_KEY={key}"
    found = [i for i, line in enumerate(lines) if line.startswith("ODDS_API_KEY=")]
    if found:
        lines[found[0]] = new_line
    else:
        lines.append(new_line)
    file.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    try:
        key = clean_key(getpass("Paste your key, then press Enter: ", echo_char="*"))
    except ValueError as error:
        print(error)
        return 1
    save_key(key)
    print("Key saved. Loading odds...")
    # Imported now, so the settings are read after the key is saved.
    from app.sync import odds

    return odds.main()


if __name__ == "__main__":
    sys.exit(main())
