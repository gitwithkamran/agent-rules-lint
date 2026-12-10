import json, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import agent_rules_lint as arl


def codes(text, **kw):
    return [f.code for f in arl.lint_text(text, **kw)]


class LintTests(unittest.TestCase):
    def test_clean_file_has_no_findings(self):
        self.assertEqual(codes("- Run `pytest -q` before each commit.\n- Use type hints on public functions.\n"), [])

    def test_vague_rule(self):
        self.assertIn("R001", codes("- Try to keep things tidy.\n"))

    def test_long_rule(self):
        self.assertIn("R002", codes("- " + "word " * 80 + "\n"))

    def test_duplicate_rule_points_at_first(self):
        f = [x for x in arl.lint_text("- Use tabs.\n- Use spaces here.\n- use tabs\n") if x.code == "R003"]
        self.assertEqual(len(f), 1); self.assertEqual(f[0].line, 3); self.assertIn("line 1", f[0].message)

    def test_contradiction(self):
        t = "- Always run the test suite before every commit.\n- Never run the test suite before a commit.\n"
        self.assertIn("R004", codes(t))

    def test_unrelated_absolutes_do_not_contradict(self):
        t = "- Always run the test suite before a commit.\n- Never push directly to the main branch.\n"
        self.assertNotIn("R004", codes(t))

    def test_missing_reference(self):
        self.assertIn("R005", codes("- Read `docs/NOPE.md` first.\n", root=ROOT))
        self.assertNotIn("R005", codes("- Read `README.md` first.\n", root=ROOT))

    def test_secret(self):
        self.assertIn("R007", codes("- Use api_key = abcdefghijklmnop1234 for calls.\n"))

    def test_code_fences_are_ignored(self):
        self.assertEqual(codes("- Run the build.\n```\n- try to do this\n```\n"), [])

    def test_prose_only_file(self):
        self.assertEqual(codes("Just some prose with no rules.\n"), ["R008"])

    def test_cli_json_and_exit_code(self):
        r = subprocess.run([sys.executable, str(ROOT / "agent_rules_lint.py"), "--json", str(ROOT / "examples")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        got = {f["code"] for f in json.loads(r.stdout)["findings"]}
        self.assertTrue({"R001", "R003", "R004", "R005"} <= got, got)

    def test_cli_missing_path(self):
        r = subprocess.run([sys.executable, str(ROOT / "agent_rules_lint.py"), "nope-dir"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
