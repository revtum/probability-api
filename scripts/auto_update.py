"""Updates everything in the background, and sets Windows up to do it every day.

Turn on:  .venv\\Scripts\\python -m scripts.auto_update --schedule
Turn off: .venv\\Scripts\\python -m scripts.auto_update --unschedule
Run once: .venv\\Scripts\\python -m scripts.auto_update

Windows runs it at the times below, or as soon as it can if the computer was off. The
output goes to logs/update.log.
"""

import argparse
import contextlib
import datetime as dt
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path
from xml.sax.saxutils import escape

from app.sync import update
from scripts import backup_picks

FOLDER = Path(__file__).parent.parent
LOG_PATH = FOLDER / "logs" / "update.log"
LARGEST_LOG = 1_000_000
TASK_NAME = "Probability API update"
# On this computer's clock. The injury report is published every morning.
TIMES = ("10:00", "17:00")


def task_xml(folder: Path = FOLDER) -> str:
    """What Windows Task Scheduler needs to know."""
    triggers = "".join(
        f"<CalendarTrigger><StartBoundary>2026-01-01T{time}:00</StartBoundary>"
        "<ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay></CalendarTrigger>"
        for time in TIMES
    )
    # pythonw is Python without a window.
    program = escape(str(folder / ".venv" / "Scripts" / "pythonw.exe"))
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>Loads new NBA games, injuries and odds for the Probability API.</Description>
  </RegistrationInfo>
  <Triggers>{triggers}</Triggers>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>true</RunOnlyIfNetworkAvailable>
    <ExecutionTimeLimit>PT1H</ExecutionTimeLimit>
  </Settings>
  <Actions>
    <Exec>
      <Command>{program}</Command>
      <Arguments>-m scripts.auto_update</Arguments>
      <WorkingDirectory>{escape(str(folder))}</WorkingDirectory>
    </Exec>
  </Actions>
</Task>"""


def schedule() -> int:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "task.xml"
        path.write_text(task_xml(), encoding="utf-16")
        code = _run("schtasks", "/Create", "/F", "/TN", TASK_NAME, "/XML", str(path))
    if code == 0:
        print(f"Windows will update the data every day at {' and '.join(TIMES)}.")
    return code


def unschedule() -> int:
    return _run("schtasks", "/Delete", "/F", "/TN", TASK_NAME)


def run_update() -> int:
    """Start the database if needed, then update. Everything printed goes to the log."""
    LOG_PATH.parent.mkdir(exist_ok=True)
    is_large = LOG_PATH.exists() and LOG_PATH.stat().st_size > LARGEST_LOG
    with LOG_PATH.open("w" if is_large else "a", encoding="utf-8", buffering=1) as log:
        with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
            print(f"\n== {dt.datetime.now():%Y-%m-%d %H:%M} ==")
            try:
                code = _start_database() or _back_up_and_update()
            except Exception:
                traceback.print_exc()
                code = 1
            print(f"{'Finished' if code == 0 else 'FAILED'} at {dt.datetime.now():%H:%M}")
    return code


def _back_up_and_update() -> int:
    # A failed backup shouldn't stop the update, but it should show up as a problem.
    try:
        backup_picks.main([])
        backed_up = True
    except Exception:
        traceback.print_exc()
        backed_up = False
    return update.main() or (0 if backed_up else 1)


def _start_database() -> int:
    if _run("docker", "info", quiet=True) != 0:
        print("Starting Docker Desktop")
        if _run("docker", "desktop", "start") != 0:
            return 1
    return _run("docker", "compose", "up", "-d", "--wait")


def _run(*command: str, quiet: bool = False) -> int:
    """Run a program without opening a window, and print what it says."""
    result = subprocess.run(
        command,
        cwd=FOLDER,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=600,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    output = (result.stdout + result.stderr).strip()
    if output and not quiet:
        print(output)
    return result.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description="Update the data, now or every day.")
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--schedule", action="store_true", help="update every day")
    choice.add_argument("--unschedule", action="store_true", help="stop updating every day")
    chosen = parser.parse_args()
    if chosen.schedule:
        return schedule()
    if chosen.unschedule:
        return unschedule()
    return run_update()


if __name__ == "__main__":
    sys.exit(main())
