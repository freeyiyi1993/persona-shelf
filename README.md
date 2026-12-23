# persona-shelf · 人物书架

人物 skill 装多了，每一个的 `description` 都会常驻上下文。这个 skill 把它们收到一个入口后面：平时只有入口的一条 description，用到谁再读谁。

| | 常驻的 description |
|---|---|
| 女娲仓库 `examples/` 的 15 个人物，各装各的 | 4109 字 |
| 同样 15 个人物，放进书架 | 76 字 |

*（2026-12-23 按 `alchaincyf/nuwa-skill` main 分支统计，只算 description 的字符数。）*

## 它做了什么

- 上架时把人物的 `SKILL.md` 改名为 `PROFILE.md`，运行时就不会把它当成独立 skill；正文和 `references/` 一个字不改。
- 自动生成 `index.json`，按名字、slug、description 里的绰号和特征找人。
- `export` 可以原样还原成独立 skill，发布到自己的仓库时仍然是标准的 `SKILL.md`。

## 安装

```bash
git clone https://github.com/freeyiyi1993/persona-shelf ~/.claude/skills/persona-shelf
cd ~/.claude/skills/persona-shelf
python3 scripts/shelf.py add owner/repo      # GitHub 仓库，或本地目录
python3 scripts/shelf.py find 芒格
```

然后直接说「用芒格的视角看看这个决定」。只依赖 Python 3.9+ 标准库和 git。

原来单独装过的人物，上架后要从 skills 目录移走，否则 description 还在常驻。

## 代价

- 点名才会找到人。原先靠某个人物自己的 description 隐式触发的说法（比如只说「第一性原理」），入口不一定接得住。
- 每次用人物多一次查找和一次读文件。
- 只有几个人物时没必要用。

## 安全

`add` 只复制文件，不执行仓库里的任何脚本，也不跟随符号链接。人物内容由各自作者维护，上架前请自己看一遍。

## 和女娲的关系

为 [女娲.skill](https://github.com/alchaincyf/nuwa-skill) 蒸馏出的人物设计，任何带 `SKILL.md` 的人物 skill 都能用。本仓库不含任何人物。

## 测试

```bash
python3 -m unittest discover -s tests
```

MIT License
