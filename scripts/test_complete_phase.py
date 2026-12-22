"""Exercise the snapshot policy in a private, temporary repository."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class PhaseSnapshots(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.git("init", "-q", "-b", "main")
        self.script = self.root / "scripts/complete_phase.py"
        self.script.parent.mkdir()
        self.script.write_bytes(Path(__file__).with_name("complete_phase.py").read_bytes())

    def git(self, *args):
        return subprocess.check_output(
            [
                "git",
                "-c",
                "user.name=Pilot",
                "-c",
                "user.email=pilot@example.invalid",
                "-c",
                "commit.gpgsign=false",
                *args,
            ],
            cwd=self.root,
            text=True,
        ).strip()

    def commit(self, name):
        file = self.root / "reports" / ("phase-0.md" if name == "0" else f"phase-{name}/README.md")
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(f"# Phase {name}\n")
        self.git("add", "scripts", "reports")
        self.git("commit", "-qm", name)
        return self.git("rev-parse", "HEAD")

    def snapshot(self, name, success=True):
        result = subprocess.run(
            [sys.executable, "-B", self.script, name], cwd=self.root, capture_output=True, text=True
        )
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)

    def test_preserves_earlier_snapshots_and_requires_intermediate_phase(self):
        for phase in range(7):
            six = self.commit(str(phase))
            self.snapshot(str(phase))
        half = self.commit("6.5")
        self.snapshot("6.5")
        self.snapshot("6.5")
        self.assertEqual(self.git("rev-parse", "phase-6"), six)
        seven = self.commit("7")
        self.snapshot("6.5", False)
        self.assertEqual(self.git("rev-parse", "phase-6.5"), half)
        self.snapshot("7")
        self.assertEqual(self.git("rev-parse", "phase-7"), seven)

    def test_rejects_dirty_missing_and_invalid_snapshots(self):
        self.commit("0")
        self.snapshot("6.5", False)
        self.snapshot("6.1", False)
        (self.root / "untracked").touch()
        self.snapshot("0", False)
        self.assertFalse(self.git("branch", "--list", "phase-*"))

    def test_seven_cannot_skip_the_architecture_snapshot(self):
        for phase in range(7):
            self.commit(str(phase))
            self.snapshot(str(phase))
        self.commit("7")
        self.snapshot("7", False)
        self.assertFalse(self.git("branch", "--list", "phase-7"))

    def test_full_compatibility_and_runtime_milestones_are_required(self):
        self.commit("0")
        for name in [*map(str, range(10)), "6.5"]:
            self.git("branch", f"phase-{name}")
        for half, following in [("9.5", "10"), ("10.5", "11")]:
            self.commit(following)
            self.snapshot(following, False)
            self.assertFalse(self.git("branch", "--list", f"phase-{following}"))
            milestone = self.commit(half)
            self.snapshot(half)
            self.snapshot(half)
            self.commit("later-" + following)
            self.snapshot(half, False)
            self.snapshot(following)
            self.assertEqual(self.git("rev-parse", f"phase-{half}"), milestone)


if __name__ == "__main__":
    unittest.main()
