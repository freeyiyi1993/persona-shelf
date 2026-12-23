import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import shelf  # noqa: E402


def skill(root: Path, name: str, desc: str, title: str) -> Path:
    d = root / name
    (d / "references").mkdir(parents=True)
    (d / "SKILL.md").write_text(f"---\nname: {name}\ndescription: |\n  {desc}\n---\n\n# {title}\n正文\n", encoding="utf-8")
    (d / "references" / "a.md").write_text("底稿", encoding="utf-8")
    return d


class ShelfTest(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.tmp = Path(self._t.name)
        self.shelf = self.tmp / "shelf"
        (self.shelf / "personas").mkdir(parents=True)
        self.src = self.tmp / "src"
        skill(self.src, "munger-perspective", "芒格的思维框架。\n  用途：投资、逆向思考", "查理·芒格 · 思维操作系统")
        skill(self.src, "feynman-perspective", "费曼的思维框架，也常提到芒格", "费曼 思维操作系统")

    def test_add_hides_skill_md_and_keeps_references(self):
        self.assertEqual(len(shelf.add(self.shelf, str(self.src))), 2)
        d = self.shelf / "personas" / "munger-perspective"
        self.assertFalse((d / "SKILL.md").exists())
        self.assertTrue((d / "PROFILE.md").exists())
        self.assertTrue((d / "references" / "a.md").exists())

    def test_find_prefers_name_over_mention(self):
        shelf.add(self.shelf, str(self.src))
        self.assertEqual([r["slug"] for r in shelf.find(self.shelf, "芒格")][0], "munger-perspective")
        self.assertEqual(shelf.find(self.shelf, "芒格")[0]["name"], "查理·芒格")
        self.assertEqual(shelf.find(self.shelf, "逆向思考")[0]["slug"], "munger-perspective")
        self.assertEqual(shelf.find(self.shelf, "不存在的人"), [])

    def test_existing_is_kept_unless_forced(self):
        shelf.add(self.shelf, str(self.src))
        p = self.shelf / "personas" / "munger-perspective" / "PROFILE.md"
        p.write_text("我改过", encoding="utf-8")
        self.assertEqual(shelf.add(self.shelf, str(self.src)), [])
        self.assertEqual(p.read_text(encoding="utf-8"), "我改过")
        self.assertEqual(len(shelf.add(self.shelf, str(self.src), force=True)), 2)

    def test_export_round_trip(self):
        shelf.add(self.shelf, str(self.src))
        out = shelf.export(self.shelf, "munger-perspective", str(self.tmp / "out"))
        a = (self.src / "munger-perspective" / "SKILL.md").read_bytes()
        self.assertEqual((out / "SKILL.md").read_bytes(), a)

    def test_name_cannot_escape_shelf(self):
        skill(self.tmp / "bad", "x", "d", "t")
        f = self.tmp / "bad" / "x" / "SKILL.md"
        f.write_text("---\nname: ../../evil\ndescription: d\n---\n# t\n", encoding="utf-8")
        self.assertEqual(shelf.add(self.shelf, str(self.tmp / "bad")), ["evil"])
        self.assertTrue((self.shelf / "personas" / "evil").is_dir())


if __name__ == "__main__":
    unittest.main()
