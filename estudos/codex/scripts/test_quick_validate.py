import tempfile
import unittest
from pathlib import Path

try:
    import yaml  # noqa: F401
except ModuleNotFoundError as exc:
    if exc.name != "yaml":
        raise
    raise unittest.SkipTest("Optional skill validation requires scripts/requirements.txt") from exc

from quick_validate import validate_skill


class ValidationTests(unittest.TestCase):
    def check(self, frontmatter, body="Instructions.\n"):
        with tempfile.TemporaryDirectory() as folder:
            skill = Path(folder) / "example-skill"
            skill.mkdir()
            (skill / "SKILL.md").write_text(
                f"---\n{frontmatter}\n---\n{body}", encoding="utf-8"
            )
            return validate_skill(skill)[0]

    def test_valid(self):
        self.assertTrue(self.check("name: example-skill\ndescription: Useful task"))

    def test_empty(self):
        self.assertFalse(self.check('name: ""\ndescription: Useful task'))
        self.assertFalse(self.check('name: example-skill\ndescription: ""'))

    def test_mismatch(self):
        self.assertFalse(self.check("name: other\ndescription: Useful task"))

    def test_unsafe_yaml(self):
        self.assertFalse(self.check("name: example-skill\ndescription: !!python/object:builtins.object {}"))

    def test_todo(self):
        self.assertFalse(self.check("name: example-skill\ndescription: Useful task", "[TODO: finish]\n"))

    def test_bundled_skills(self):
        root = Path(__file__).resolve().parents[1] / "skills"
        for name in ("skill-creator", "review-agent"):
            with self.subTest(name=name):
                valid, message = validate_skill(root / name)
                self.assertTrue(valid, message)


if __name__ == "__main__":
    unittest.main()
