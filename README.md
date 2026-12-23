# persona-shelf · 人物书架

人物 skill 装多了，每一个的 `description` 都会常驻上下文；点到谁，又要把一整份画像读进来。这个 skill 把它们收到一个入口后面，分层加载：

| 层 | 什么时候读 | 读什么 | 女娲 `examples/` 15 个人物实测 |
|---|---|---|---|
| 1 | 一直在 | 入口的一条 description | 76 字（各装各的合计 4109 字） |
| 2 | 点名某人 | `open`：必读的节（怎么扮演、是谁、怎么说话、边界）＋其余各节的目录 | 平均 6434 字（整份平均 13014 字） |
| 3 | 按问题 | `read 4.2`：只读相关的那一节 | 每节几百字 |
| 4 | 用到案例、原话时 | `read references/casebook.md#3`：附带文件里的一节 | 每节几百字 |

*（2026-12-23 按 `alchaincyf/nuwa-skill` main 分支统计，单位是字符。）*

## 它做了什么

- 上架时把人物的 `SKILL.md` 改名为 `PROFILE.md`，运行时就不会把它当成独立 skill；正文和 `references/` 一个字不改。
- 自动生成 `index.json`，按名字、slug、description 里的绰号和特征找人。
- 正文的目录现读现算，每节带编号、字数和第一句话，改了 `PROFILE.md` 不用重建。
- 不会悄悄漏内容：没有直接给出的节都列在目录里；全文 3000 字以内，或认不出哪些是必读节的，直接给全文。
- `export` 可以原样还原成独立 skill，发布到自己的仓库时仍然是标准的 `SKILL.md`。

## 安装

```bash
git clone https://github.com/freeyiyi1993/persona-shelf ~/.claude/skills/persona-shelf
cd ~/.claude/skills/persona-shelf
python3 scripts/shelf.py add owner/repo      # GitHub 仓库，或本地目录
python3 scripts/shelf.py find 芒格
python3 scripts/shelf.py open munger-perspective          # 必读的节 + 目录
python3 scripts/shelf.py read munger-perspective 3.1 4.1  # 只读这两节
```

然后直接说「用芒格的视角看看这个决定」。只依赖 Python 3.9+ 标准库和 git。

原来单独装过的人物，上架后要从 skills 目录移走，否则 description 还在常驻。

## 代价

- 点名才会找到人。原先靠某个人物自己的 description 隐式触发的说法（比如只说「第一性原理」），入口不一定接得住。
- 每次用人物多两三次命令。模型如果只看目录就回答，会答得浅，所以入口里写明了先补读相关的节。
- 必读的节靠标题里的关键词认（规则、我是谁、身份、表达、边界……），标题写得特别的画像可能认不全，但会列在目录里。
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
