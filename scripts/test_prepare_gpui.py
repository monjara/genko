import json
import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path


prepare = runpy.run_path(str(Path(__file__).with_name("prepare-gpui.py")))["prepare"]


class PrepareGpuiTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        source = self.root / "upstream"
        source.mkdir()
        subprocess.run(["git", "init", "--quiet", str(source)], check=True)
        (source / "example.txt").write_text("original\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(source), "add", "example.txt"], check=True)
        subprocess.run(
            ["git", "-C", str(source), "-c", "user.name=Test", "-c",
             "user.email=test@example.invalid", "-c", "commit.gpgsign=false",
             "commit", "--quiet", "-m", "Initial source"],
            check=True,
        )
        revision = subprocess.check_output(
            ["git", "-C", str(source), "rev-parse", "HEAD"], text=True
        ).strip()
        self.repository = self.root / "app"
        self.repository.mkdir()
        dependency = f'{{ git = {json.dumps(str(source))}, rev = "{revision}" }}'
        (self.repository / "Cargo.toml").write_text(
            f"[workspace.dependencies]\ngpui = {dependency}\ngpui_platform = {dependency}\n",
            encoding="utf-8",
        )
        patches = self.repository / "patches" / "gpui"
        patches.mkdir(parents=True)
        self.patch = patches / "0001-example.patch"
        self.patch.write_text(
            "--- a/example.txt\n+++ b/example.txt\n@@ -1 +1 @@\n-original\n+patched\n",
            encoding="utf-8",
        )
        self.destination = self.repository / "vendor" / "gpui"

    def test_prepare_and_repeat_without_upstream(self):
        prepare(self.repository)
        self.assertEqual((self.destination / "example.txt").read_text(), "patched\n")
        (self.root / "upstream").rename(self.root / "offline-upstream")
        prepare(self.repository)

    def test_preserves_local_edits(self):
        prepare(self.repository)
        source = self.destination / "example.txt"
        source.write_text("local edit\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Move it aside"):
            prepare(self.repository)
        self.assertEqual(source.read_text(), "local edit\n")

    def test_changed_patch_requires_explicit_recreation(self):
        prepare(self.repository)
        self.patch.write_text(self.patch.read_text().replace("+patched", "+updated"))
        with self.assertRaisesRegex(ValueError, "Move it aside"):
            prepare(self.repository)
        self.assertEqual((self.destination / "example.txt").read_text(), "patched\n")

    def test_failed_patch_does_not_publish_partial_source(self):
        self.patch.write_text(self.patch.read_text().replace("-original", "-missing"))
        with self.assertRaises(subprocess.CalledProcessError):
            prepare(self.repository)
        self.assertFalse(self.destination.exists())
        self.assertEqual(list(self.destination.parent.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
