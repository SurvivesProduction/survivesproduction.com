import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import ci_lint  # noqa: E402

SHA = "a" * 40
GOOD = """name: x
on:
  pull_request:
permissions:
  contents: read
jobs:
  a:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@%s
      - run: echo hi
""" % SHA
PIN = "actions/checkout@" + SHA


def errs(text):
    return ci_lint.lint_text(text)


class CiLint(unittest.TestCase):
    def test_good_is_clean(self):
        self.assertEqual(errs(GOOD), ([], []))

    def test_pull_request_target_rejected(self):
        e, _ = errs(GOOD.replace("pull_request:", "pull_request_target:"))
        self.assertTrue(any("pull_request_target" in x for x in e))
        self.assertTrue(any("does not include pull_request" in x for x in e))

    def test_pull_request_target_in_comment_ignored(self):
        self.assertEqual(errs(GOOD + "# never pull_request_target\n"), ([], []))

    def test_extra_trigger_rejected(self):
        e, _ = errs(GOOD.replace("  pull_request:", "  pull_request:\n  push:"))
        self.assertTrue(any("only pull_request" in x for x in e))

    def test_missing_on_rejected(self):
        e, _ = errs(GOOD.replace("on:\n  pull_request:\n", ""))
        self.assertTrue(any("'on:'" in x for x in e))

    def test_secrets_rejected(self):
        e, _ = errs(GOOD + "      - run: echo ${{ secrets.TOKEN }}\n")
        self.assertTrue(any("secrets" in x for x in e))
        e, _ = errs(GOOD + "  b:\n    secrets: inherit\n")
        self.assertTrue(any("secrets" in x for x in e))

    def test_permissions_missing_or_wrong(self):
        e, _ = errs(GOOD.replace("permissions:\n  contents: read\n", ""))
        self.assertTrue(any("permissions" in x for x in e))
        e, _ = errs(GOOD.replace("contents: read", "contents: write"))
        self.assertTrue(any("write" in x for x in e))
        e, _ = errs(GOOD.replace("permissions:\n  contents: read", "permissions: write-all"))
        self.assertTrue(e)
        e, _ = errs(GOOD.replace("contents: read", "contents: read\n  pull-requests: write"))
        self.assertTrue(any("write" in x for x in e))

    def test_unpinned_uses_rejected(self):
        for ref in ("actions/checkout@v4", "actions/checkout", "actions/checkout@" + "a" * 39,
                    "actions/checkout@" + "A" * 40):
            e, t = errs(GOOD.replace(PIN, ref))
            self.assertTrue(any("not pinned" in x for x in e), ref)
            self.assertEqual(t, [])

    def test_docker_uses_rejected(self):
        e, _ = errs(GOOD.replace(PIN, "docker://alpine:3"))
        self.assertTrue(any("docker://" in x for x in e))

    def test_local_uses_ok(self):
        self.assertEqual(errs(GOOD.replace(PIN, "./.github/actions/x")), ([], []))

    def test_todo_pin_reported_not_error(self):
        e, t = errs(GOOD.replace(PIN, "actions/checkout@v4 # TODO pin"))
        self.assertEqual(e, [])
        self.assertEqual(len(t), 1)

    def test_strict_fails_on_todo(self):
        text = GOOD.replace(PIN, "actions/checkout@v4 # TODO pin")
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "w.yml")
            Path(f).write_text(text)
            self.assertEqual(ci_lint.main([f]), 0)
            self.assertEqual(ci_lint.main(["--strict", f]), 1)

    def test_real_workflow_has_no_errors(self):
        e, t = errs((ROOT / ".github" / "workflows" / "ci.yml").read_text())
        self.assertEqual(e, [])

    def test_real_workflow_job_graph(self):
        text = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
        self.assertIn("site-ci-ok:", text)
        self.assertIn("needs: [static-checks, workflow-lint, browser-tests]", text)
        self.assertIn("if: ${{ always() }}", text)


if __name__ == "__main__":
    unittest.main()
