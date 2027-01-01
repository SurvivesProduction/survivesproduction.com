"""SEC-163: the dependency audit workflow covers brand/requirements.txt, and its one ignored
Pillow advisory (CVE-2026-137940, ImageMath) stays unreachable from brand/."""
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WORKFLOW = os.path.join(ROOT, ".github", "workflows", "deps-audit.yml")


class DepsAuditTest(unittest.TestCase):
    def test_workflow_audits_brand_requirements(self):
        with open(WORKFLOW, encoding="utf-8") as f:
            wf = f.read()
        self.assertIn("pip_audit", wf)
        self.assertIn("-r brand/requirements.txt", wf)

    def test_only_the_reviewed_advisory_is_ignored(self):
        with open(WORKFLOW, encoding="utf-8") as f:
            wf = f.read()
        self.assertEqual(re.findall(r"--ignore-vuln\s+(\S+)", wf), ["CVE-2026-137940"])

    def test_brand_code_never_uses_imagemath(self):
        for name in os.listdir(HERE):
            if name.endswith(".py") and name != os.path.basename(__file__):
                with open(os.path.join(HERE, name), encoding="utf-8") as f:
                    self.assertNotIn("ImageMath", f.read(), name)


if __name__ == "__main__":
    unittest.main()
