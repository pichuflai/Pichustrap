from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class RepositoryHygieneTests(unittest.TestCase):
    def test_gitignore_excludes_local_secrets_and_runtime_state(self):
        rules = (ROOT / ".gitignore").read_text(encoding="utf-8")
        for rule in (".env", ".env.*", "!.env.example", "credentials.json",
                     "secrets.json", "tokens.json", "cookies.txt", "config.json",
                     "benchmark-history.json", "*.log", "*.tmp", "*.bak",
                     "__pycache__/", ".pytest_cache/"):
            self.assertIn(rule, rules)

    def test_gitignore_does_not_hide_shareable_env_example(self):
        rules = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("!.env.example", rules)


if __name__ == "__main__":
    unittest.main()
