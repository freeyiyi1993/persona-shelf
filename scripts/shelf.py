#!/usr/bin/env python3
"""人物书架：很多个人物 skill 共用一个入口，只有入口的 description 常驻上下文。"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRONTMATTER = re.compile(r"\A\ufeff?---\s*\n(.*?)\n---\s*\n", re.S)
SKIP = shutil.ignore_patterns(".git", ".DS_Store", "__pycache__", "node_modules")


def frontmatter(text: str) -> dict:
    """只取 name 和 description；支持单行、引号、| 和 > 多行写法。"""
    m = FRONTMATTER.match(text)
    out, key = {}, None
    for line in m.group(1).split("\n") if m else []:
        kv = re.match(r"([A-Za-z_-]+):\s*(.*)$", line)
        if kv:
            key, value = kv.group(1), kv.group(2).strip()
            out[key] = "" if re.fullmatch(r"[|>][+-]?", value) else value.strip("\"'")
        elif key and line.strip():
            out[key] = f"{out[key]} {line.strip()}".strip()
    return out


def slug_of(folder: Path, meta: dict) -> str:
    raw = meta.get("name") or folder.name
    slug = re.sub(r"[^\w-]+", "-", raw).strip("-").lower()
    if not slug:
        raise SystemExit(f"取不出名字：{folder}")
    return slug


def display_name(slug: str, text: str) -> str:
    h1 = re.search(r"^#\s+(.+)$", FRONTMATTER.sub("", text), re.M)
    if not h1:
        return slug
    return re.split(r"\s+[·|—]\s*|\s*[|:：]\s*|\s+思维|的思维", h1.group(1).strip())[0].strip() or slug


def build_index(shelf: Path) -> list:
    rows = []
    for profile in sorted((shelf / "personas").glob("*/PROFILE.md")):
        text = profile.read_text(encoding="utf-8", errors="replace")
        slug = profile.parent.name
        rows.append({"slug": slug, "name": display_name(slug, text), "description": frontmatter(text).get("description", "")})
    (shelf / "index.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return rows


def load_index(shelf: Path) -> list:
    path = shelf / "index.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else build_index(shelf)


def add(shelf: Path, source: str, force: bool = False) -> list:
    src = Path(source).expanduser()
    if src.is_dir():
        return _add_dir(shelf, src, force)
    if not re.fullmatch(r"(https://github\.com/)?[\w.-]+/[\w.-]+?(\.git)?/?", source):
        raise SystemExit(f"既不是目录，也不是 GitHub 仓库：{source}")
    url = source if source.startswith("https://") else f"https://github.com/{source}"
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / url.rstrip("/").removesuffix(".git").rsplit("/", 1)[-1]
        if subprocess.run(["git", "clone", "--quiet", "--depth", "1", url, str(repo)]).returncode:
            raise SystemExit(f"拉取失败：{url}")
        return _add_dir(shelf, repo, force)


def _add_dir(shelf: Path, src: Path, force: bool) -> list:
    # 根目录就是一个人物时只收它自己，里面的示例不算；否则收下面每一个
    if (src / "SKILL.md").is_file():
        found = [src]
    else:
        found = sorted(p.parent for p in src.rglob("SKILL.md") if ".git" not in p.parts)
    if not found:
        raise SystemExit(f"没找到 SKILL.md：{src}")
    added = []
    for folder in found:
        slug = slug_of(folder, frontmatter((folder / "SKILL.md").read_text(encoding="utf-8", errors="replace")))
        dest = shelf / "personas" / slug
        if dest.exists():
            if not force:
                print(f"跳过 {slug}：书架上已有，要覆盖加 --force", file=sys.stderr)
                continue
            shutil.rmtree(dest)
        # 不跟随符号链接，免得把仓库外的文件带进来
        shutil.copytree(folder, dest, symlinks=True, ignore=SKIP)
        (dest / "SKILL.md").rename(dest / "PROFILE.md")
        added.append(slug)
    build_index(shelf)
    return added


def export(shelf: Path, slug: str, target: str) -> Path:
    src, dest = shelf / "personas" / slug, Path(target).expanduser() / slug
    if not (src / "PROFILE.md").is_file():
        raise SystemExit(f"书架上没有：{slug}")
    if dest.exists():
        raise SystemExit(f"目标已存在：{dest}")
    shutil.copytree(src, dest, symlinks=True)
    (dest / "PROFILE.md").rename(dest / "SKILL.md")
    return dest


def find(shelf: Path, query: str, limit: int = 5) -> list:
    q = re.sub(r"\s+", " ", query.strip().lower())
    words = [w for w in re.split(r"[\s,，、]+", q) if w]
    scored = []
    for row in load_index(shelf):
        name = f'{row["name"]} {row["slug"].replace("-", " ")}'.lower()
        desc = row["description"].lower()
        score = 100 * (q == row["slug"] or q == row["name"].lower()) + 50 * (q in name) + 20 * (q in desc)
        score += sum(5 * (w in name) + 2 * (w in desc) for w in words)
        if score:
            scored.append((-score, row["slug"], row))
    return [row for _, _, row in sorted(scored, key=lambda s: s[:2])[:limit]]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--shelf", type=Path, default=ROOT, help="书架目录，默认是本 skill 所在目录")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add")
    p.add_argument("source")
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("find")
    p.add_argument("query")
    p = sub.add_parser("export")
    p.add_argument("slug")
    p.add_argument("target")
    sub.add_parser("list")
    sub.add_parser("index")
    a = ap.parse_args(argv)
    (a.shelf / "personas").mkdir(parents=True, exist_ok=True)
    if a.cmd == "add":
        added = add(a.shelf, a.source, a.force)
        print(f"上架 {len(added)} 位：{'、'.join(added)}" if added else "没有新增")
    elif a.cmd == "export":
        print(export(a.shelf, a.slug, a.target))
    elif a.cmd == "index":
        print(f"索引已重建：{len(build_index(a.shelf))} 位")
    else:
        rows = load_index(a.shelf) if a.cmd == "list" else find(a.shelf, a.query)
        for r in rows:
            print(f'{r["slug"]}\t{r["name"]}\t{a.shelf / "personas" / r["slug"] / "PROFILE.md"}')
        if not rows:
            print("书架上没有匹配的人物", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
