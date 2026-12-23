#!/usr/bin/env python3
"""人物书架：很多个人物 skill 共用一个入口，只有入口的 description 常驻；人物正文按节读，不整份加载。"""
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
HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
# 每次都要先读的节：怎么扮演、是谁、怎么说话、哪些事不能答。其余只进目录，用到再读
CORE = re.compile(r"规则|規則|怎么用我|使用说明|使用方法|工作流|路由|我是谁|身份|定位|表达|表達|说话|声音|语气|边界|邊界|免责|"
                  r"STOP|CHECKPOINT|\b(rules?|usage|how to use|workflow|identity|who i am|voice|style|boundar\w*|limits|limitations|disclaimer)\b", re.I)
SMALL = 3000  # 全文不到这么多字就不拆了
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


def sections(text: str) -> tuple:
    """按标题切开，返回 (开头, 节)。节的编号是 3 或 3.2，正文含自己的标题；代码块里的 # 不算标题。"""
    lines, heads, fence = FRONTMATTER.sub("", text).splitlines(keepends=True), [], None
    for i, line in enumerate(lines):
        mark = re.match(r"\s{0,3}(```+|~~~+)", line)
        if mark and (fence is None or mark.group(1).startswith(fence)):
            fence = mark.group(1) if fence is None else None
        elif fence is None and (m := HEADING.match(line.rstrip("\r\n"))):
            heads.append((i, len(m.group(1)), m.group(2)))
    levels = [lv for _, lv, _ in heads]
    top = next((lv for lv in sorted(set(levels)) if levels.count(lv) > 1), min(levels, default=0))
    heads = [h for h in heads if h[1] in (top, top + 1)]
    while heads and heads[0][1] != top:
        heads.pop(0)
    out, a, b = [], 0, 0
    for n, (i, lv, title) in enumerate(heads):
        end = next((j for j, other, _ in heads[n + 1:] if other <= lv), len(lines))
        a, b = (a + 1, 0) if lv == top else (a, b + 1)
        out.append({"no": f"{a}.{b}" if b else str(a), "title": title, "text": "".join(lines[i:end])})
    return "".join(lines[:heads[0][0]] if heads else lines), out


def hint(section: dict) -> str:
    """正文第一句，帮着判断要不要读这一节。"""
    for line in section["text"].splitlines()[1:]:
        line = re.sub(r"[*_`>|]|^\s*[-\d.]+\s+", "", line).strip()
        if line and not line.startswith(("#", "---", ":--")):
            return line[:40] + ("…" if len(line) > 40 else "")
    return ""


def toc(secs: list, skip=()) -> str:
    rows = []
    for s in secs:
        if s["no"].split(".")[0] in skip:
            continue
        has_children = any(o["no"].startswith(s["no"] + ".") for o in secs)
        note = "" if has_children else hint(s)
        rows.append(f'{"  " * s["no"].count(".")}{s["no"]} {s["title"]}（{len(s["text"])} 字）{"：" + note if note else ""}')
    return "\n".join(rows)


def persona_file(shelf: Path, slug: str, name: str = "PROFILE.md") -> Path:
    if slug in ("", ".", "..") or re.search(r"[/\\]", slug):
        raise SystemExit(f"人物名不对：{slug}")
    base = (shelf / "personas" / slug).resolve()
    path = (base / name).resolve()
    if not path.is_relative_to(base):
        raise SystemExit(f"不在这个人物的目录里：{name}")
    if not path.is_file():
        raise SystemExit(f"没有这个文件：{slug}/{name}")
    return path


def attachments(shelf: Path, slug: str) -> str:
    """运行时资料逐个列；调研底稿和素材只报数量，核对出处时才用得上。"""
    base, rows, drafts = shelf / "personas" / slug, [], 0
    for f in sorted(base.rglob("*.md")):
        rel = f.relative_to(base).as_posix()
        if rel == "PROFILE.md" or f.is_symlink():
            continue
        if re.search(r"(^|/)(research|sources|log|tests?)/|(^|/)(README|FIDELITY|LICENSE|CHANGELOG|SKILL-v\d+)", rel, re.I):
            drafts += 1
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        rows.append(f"{rel}（{len(text)} 字，{sum('.' not in s['no'] for s in sections(text)[1])} 节）")
    if drafts:
        rows.append(f"另有 {drafts} 份调研底稿和说明，核对出处时才读")
    return "\n".join(rows)


def open_persona(shelf: Path, slug: str) -> str:
    text = persona_file(shelf, slug).read_text(encoding="utf-8", errors="replace")
    body = FRONTMATTER.sub("", text)
    intro, secs = sections(text)
    tops = [s for s in secs if "." not in s["no"]]
    core = [s for s in tops if CORE.search(s["title"])]
    files = attachments(shelf, slug)
    tail = f"\n\n【附带文件】\n{files}" if files else ""
    if len(body) <= SMALL or not core or len(core) == len(tops):
        return f"【{slug}】全文 {len(body)} 字\n\n{body.strip()}{tail}"
    shown = intro.strip() + "\n\n" + "\n".join(s["text"].strip() + "\n" for s in core)
    return (f"【{slug}】全文 {len(body)} 字，下面是必读的 {len(core)} 节，共 {len(shown)} 字\n\n{shown.strip()}\n\n"
            f"【还没读的节】按问题挑相关的读：read {slug} <编号> [编号…]\n{toc(secs, {s['no'] for s in core})}{tail}")


def read(shelf: Path, slug: str, targets: list) -> str:
    out = []
    for target in targets:
        name, _, no = ("PROFILE.md", "", target) if re.fullmatch(r"\d+(\.\d+)?", target) else target.partition("#")
        text = persona_file(shelf, slug, name).read_text(encoding="utf-8", errors="replace")
        hit = [s for s in sections(text)[1] if s["no"] == no]
        if no and not hit:
            raise SystemExit(f"{name} 没有第 {no} 节，先看目录：toc {slug} {name}")
        out.append((hit[0]["text"] if no else text).strip())
    return "\n\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--shelf", type=Path, default=ROOT, help="书架目录，默认是本 skill 所在目录")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add")
    p.add_argument("source")
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("find")
    p.add_argument("query")
    p = sub.add_parser("open")
    p.add_argument("slug")
    p = sub.add_parser("toc")
    p.add_argument("slug")
    p.add_argument("file", nargs="?", default="PROFILE.md")
    p = sub.add_parser("read")
    p.add_argument("slug")
    p.add_argument("targets", nargs="+", help="节编号（3、3.2），或附带文件（references/casebook.md、references/casebook.md#3）")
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
    elif a.cmd == "open":
        print(open_persona(a.shelf, a.slug))
    elif a.cmd == "toc":
        print(toc(sections(persona_file(a.shelf, a.slug, a.file).read_text(encoding="utf-8", errors="replace"))[1]))
    elif a.cmd == "read":
        print(read(a.shelf, a.slug, a.targets))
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
