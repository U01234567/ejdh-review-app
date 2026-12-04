"""start.py: set up and update the EJDH Review App, in the terminal. Standard library only.

Started by start_EJDH-Review_Windows.bat, start_EJDH-Review_Mac.command or
start_EJDH-Review_Linux.sh, which only find a Python that is new enough. The steps:

1. Check Python (3.12 or newer).
2. Offer a newer version from GitHub ("Update now?"), when this is a Git copy. /projects/ is never touched.
3. Create .venv and install requirements.txt.
4. Create /projects/ the first time.
5. Open the app in the browser.

Every line is also written to start_EJDH-Review.log in the repository folder.
"""

import os
import platform
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "start_EJDH-Review.log"
WINDOWS = os.name == "nt"
VENV_PYTHON = ROOT / ".venv" / ("Scripts/python.exe" if WINDOWS else "bin/python")


def say(line: str = "") -> None:
    """Print a line and add it to the log."""
    print(line)
    with LOG.open("a", encoding="utf-8") as log:
        log.write(line + "\n")


def run(command: list[str]) -> subprocess.CompletedProcess:
    """Run a command in the repository folder; its output goes to the log, not the screen."""
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    with LOG.open("a", encoding="utf-8") as log:
        log.write(f"$ {' '.join(command)}\n{result.stdout}{result.stderr}\n")
    return result


def ask(question: str) -> bool:
    """A yes/no question; no means no, and so does having no terminal to ask in."""
    return sys.stdin.isatty() and input(f"{question} [y/N] ").strip().lower() == "y"


def version_in(settings_text: str) -> str:
    """The APP_VERSION written in a config/settings.py text."""
    found = re.search(r'APP_VERSION[^"\']*["\']([^"\']+)["\']', settings_text)
    return found.group(1) if found else "unknown"


def check_python(say) -> str:
    """Stop when Python is too old; otherwise report its version."""
    say("Checking whether Python is installed and new enough (3.12 or newer)")
    if sys.version_info < (3, 12):
        raise SystemExit(f"Python 3.12 or newer is needed; this is {platform.python_version()}.")
    return f"Python {platform.python_version()} found"


def offer_update(say) -> str:
    """Compare the version here with the one on GitHub, and update after a yes (then start again)."""
    say("Checking whether this is a Git copy and Git is installed")
    if not (ROOT / ".git").is_dir() or not shutil.which("git"):
        return "Not a Git copy, or Git is not installed: update check skipped"
    say("Asking GitHub whether a newer version exists (nothing else is sent)")
    if run(["git", "fetch", "origin"]).returncode != 0:
        return "GitHub could not be reached: continuing with the version on this computer"
    branch = run(["git", "rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip()
    local = version_in((ROOT / "config" / "settings.py").read_text(encoding="utf-8"))
    newest = version_in(run(["git", "show", f"origin/{branch}:config/settings.py"]).stdout)
    if newest in (local, "unknown"):
        return f"Version {local} is the newest version"
    if not ask(f"Version {newest} is available; you have v{local}. Update now? Your projects/ folder is kept either way."):
        return f"Staying on v{local}; v{newest} is available"
    if run(["git", "pull", "--ff-only"]).returncode != 0:
        raise SystemExit("The update failed, probably because files of the app itself were changed here. See the log.")
    say(f"Updated to v{newest}. Start again to continue with the new version.")
    raise SystemExit(0)


def install_packages(say) -> str:
    """Create .venv when it is missing, and install requirements.txt into it."""
    say("Checking whether the app's own package folder (.venv) exists")
    if not VENV_PYTHON.exists():
        say("Creating .venv inside the app folder (nothing is installed anywhere else on this computer)")
        if run([sys.executable, "-m", "venv", str(ROOT / ".venv")]).returncode != 0:
            raise SystemExit("Could not create .venv. See the log.")
    say("Installing the packages from requirements.txt into .venv (the first time this takes a minute or two)")
    result = run([str(VENV_PYTHON), "-m", "pip", "install", "--disable-pip-version-check", "--no-cache-dir", "-q",
                  "-r", "requirements.txt"])
    if result.returncode != 0:
        raise SystemExit(f"Installing the packages failed:\n{result.stderr.strip()[-600:]}")
    return "All packages are installed in .venv"


def create_projects(say) -> str:
    """Create projects/ the first time; an existing folder is never touched."""
    say("Checking whether the projects/ folder exists")
    projects = ROOT / "projects"
    if projects.exists():
        return "projects/ is there (every manuscript you import gets its own folder in it)"
    projects.mkdir()
    return "Created projects/ (every manuscript you import gets its own folder in it)"


def main() -> None:
    """Run the steps in order, then open the app."""
    LOG.write_text("", encoding="utf-8")
    version = version_in((ROOT / "config" / "settings.py").read_text(encoding="utf-8"))
    line = "-" * 64
    say(line)
    say(f"EJDH Review App (v{version})")
    say(line)
    say("The last check of an accepted manuscript before typesetting.")
    say("Runs on this computer only; the app never sends a manuscript anywhere.")
    say(f"Folder: {ROOT}")
    say(line)
    say("Starting in 10 seconds... (Ctrl+C cancels)")
    with LOG.open("a", encoding="utf-8") as log:
        log.write(f"{platform.platform()} · Python {platform.python_version()}\n")
    try:
        time.sleep(10)
    except KeyboardInterrupt:
        raise SystemExit("\nCancelled.") from None
    steps = [("Python", check_python), ("Updates", offer_update), ("Packages", install_packages),
             ("Projects folder", create_projects)]
    double = "=" * 64
    for number, (title, step) in enumerate(steps, start=1):
        say("")
        say(double)
        say(f"Step {number}/{len(steps)}  |  {title}")
        say(line)
        say(f"- {step(lambda text: say(f'- {text}'))}")
        say(double)
    say("")
    say("Ready. Opening the app in your browser (close this window to stop the app).")
    subprocess.run([str(VENV_PYTHON), "manage.py", "review"], cwd=ROOT)


if __name__ == "__main__":
    main()
