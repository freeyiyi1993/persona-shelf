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

    def profile(self, body: str, name="p-perspective", **files) -> None:
        d = self.src.parent / "one" / name
        (d / "references").mkdir(parents=True)
        (d / "SKILL.md").write_text(f"---\nname: {name}\ndescription: d\n---\n{body}", encoding="utf-8")
        for f, text in files.items():
            (d / "references" / f"{f}.md").write_text(text, encoding="utf-8")
        shelf.add(self.shelf, str(d))

    def test_open_loads_core_and_only_lists_the_rest(self):
        long = "细节" * 1000
        self.profile(f"# 甲\n引言\n## 角色扮演规则\n用我说话\n## 心智模型\n### 反过来想\n先问怎么会失败。{long}\n"
                     f"### 能力圈\n只碰懂的。{long}\n## 诚实边界\n不谈医疗\n```\n# 不是标题\n```\n", casebook="## 案例一\n甲\n## 案例二\n乙\n")
        out = shelf.open_persona(self.shelf, "p-perspective")
        for s in ("用我说话", "不谈医疗", "2.1 反过来想", "先问怎么会失败", "2.2 能力圈", "references/casebook.md"):
            self.assertIn(s, out)
        self.assertNotIn(long, out)
        self.assertNotIn("不是标题（", out)
        self.assertIn(long, shelf.read(self.shelf, "p-perspective", ["2.1"]))
        self.assertNotIn("只碰懂的", shelf.read(self.shelf, "p-perspective", ["2.1"]))
        self.assertEqual(shelf.read(self.shelf, "p-perspective", ["references/casebook.md#2"]), "## 案例二\n乙")

    def test_open_never_drops_content_silently(self):
        # 短的、认不出必读节的，都给全文
        self.profile("# 甲\n## 角色扮演规则\nA\n## 心智模型\nB\n")
        self.assertIn("B", shelf.open_persona(self.shelf, "p-perspective"))
        self.profile("# 乙\n## 甲乙\n" + "长" * 4000 + "\n## 丙丁\n尾巴\n", name="q")
        self.assertIn("尾巴", shelf.open_persona(self.shelf, "q"))

    def test_read_stays_inside_persona(self):
        self.profile("# 甲\n正文\n")
        for bad in ("../../../index.json", "/etc/hosts"):
            with self.assertRaises(SystemExit):
                shelf.read(self.shelf, "p-perspective", [bad])
        with self.assertRaises(SystemExit):
            shelf.open_persona(self.shelf, "../..")


if __name__ == "__main__":
    unittest.main()
