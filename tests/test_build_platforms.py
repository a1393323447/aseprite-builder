"""Exercise the workflow's platform selector without starting a build."""

import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest


WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/build_and_release.yaml"
KEYS = ("windows", "linux", "macos")
RUNNERS = ["windows-latest", "ubuntu-24.04", "macOS-latest"]


class BuildPlatformTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Read the inline Python step without adding a YAML dependency.
        workflow = WORKFLOW.read_text(encoding="utf-8")
        step = workflow.split("id: platforms", 1)[1].split("\n      - ", 1)[0]
        cls.script = textwrap.dedent(step.split("run: |\n", 1)[1])

    def select(self, event, inputs, expected):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "output"
            env = dict(os.environ, GITHUB_EVENT_NAME=event, GITHUB_OUTPUT=str(output),
                       DISPATCH_INPUTS=json.dumps(inputs))
            result = subprocess.run([sys.executable, "-c", self.script], env=env,
                                    capture_output=True, text=True)
            if not expected:
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Select at least one", result.stderr)
                self.assertFalse(output.exists())
                return
            self.assertEqual(result.returncode, 0, result.stderr)
            name, value = output.read_text().split("=", 1)
            self.assertEqual(name, "runners")
            self.assertEqual(json.loads(value), expected)

    def test_push_uses_all_platforms(self):
        self.select("push", None, RUNNERS)

    def test_omitted_platforms_default_to_enabled(self):
        self.select("workflow_dispatch", {}, RUNNERS)
        self.select("workflow_dispatch", {"publish": False}, RUNNERS)
        self.select("workflow_dispatch", {"windows": False}, RUNNERS[1:])

    def test_all_platform_combinations_with_and_without_publish(self):
        for flags in itertools.product((True, False), repeat=4):
            inputs = dict(zip((*KEYS, "publish"), flags))
            with self.subTest(inputs=inputs):
                expected = [os_name for os_name, enabled in zip(RUNNERS, flags) if enabled]
                self.select("workflow_dispatch", inputs, expected)
