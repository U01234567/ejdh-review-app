"""The repository itself: executable start files, a valid criteria.toml, and an up-to-date docs/criteria.md."""

import subprocess
import unittest
from pathlib import Path

from review import criteria

ROOT = Path(__file__).resolve().parents[2]


class RepositoryTests(unittest.TestCase):
    def test_mac_and_linux_start_files_are_executable_in_git(self):
        if not (ROOT / ".git").exists():
            self.skipTest("not a Git copy (unpacked from a zip): the executable bits are checked on GitHub")
        for name in ("start_EJDH-Review_Mac.command", "start_EJDH-Review_Linux.sh"):
            mode = subprocess.run(["git", "ls-files", "-s", name], cwd=ROOT, capture_output=True, text=True).stdout[:6]
            if not mode:
                self.skipTest(f"{name} is not added to Git yet: after git add, run "
                              "git update-index --chmod=+x start_EJDH-Review_Mac.command start_EJDH-Review_Linux.sh")
            self.assertEqual(mode, "100755", f"{name} must be committed as executable (git update-index --chmod=+x {name})")

    def test_criteria_toml_is_valid(self):
        data = criteria.load(ROOT / "criteria.toml")
        self.assertGreater(len(data["criterion"]), 40)
        self.assertTrue(all(c["id"][0] in "GX" for c in data["criterion"]))

    def test_criteria_doc_is_up_to_date(self):
        data = criteria.load(ROOT / "criteria.toml")
        self.assertEqual((ROOT / "docs" / "criteria.md").read_text(encoding="utf-8"), criteria.as_markdown(data),
                         "docs/criteria.md is out of date: run python manage.py criteria_doc")

    def test_only_the_lookup_module_goes_online(self):
        """docs/decisions.md: exactly one module makes network connections, so the promise to authors can be kept."""
        for file in list((ROOT / "review").glob("*.py")) + list((ROOT / "review" / "checks").glob("*.py")):
            text = file.read_text(encoding="utf-8")
            if file.name != "lookup.py":
                self.assertNotIn("urllib", text, f"{file.name} must not go online; ask review.lookup")
                self.assertNotIn("import socket", text, file.name)
