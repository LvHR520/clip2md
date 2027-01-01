# AGENTS.md

给编码助手读的项目说明书。人读的版本在 [README.md](README.md)。

## 这个项目是什么

`clip2md` 把 HTML 转成干净 Markdown：剪贴板、文件、stdin 三路输入，纯标准库，
无第三方依赖。核心在 `clip2md/converter.py`（`html.parser` 建树 + 渲染器），
CLI 在 `clip2md/cli.py`。

## 怎么跑起来

```powershell
cd clip2md
python -m clip2md --file examples/demo-page.html --stats
python -m clip2md --file examples/article.html --out out.md
```

安装成命令（可选，不装也能 `python -m clip2md`）：

```powershell
pip install .
```

## 验证改动的命令

改完必须跑这几条，全部通过才算没弄坏：

```powershell
# 1. 语法
python -m compileall -q clip2md

# 2. 单元测试（52 个，覆盖解析、渲染、CLI、编码）
python -m unittest discover -s tests

# 3. 核心链路：真实页面样例 -> Markdown，并检查关键结构
python -m clip2md --file examples/article.html --stats | Out-Null
python -m clip2md --file examples/demo-page.html | Select-String '^\| Platform'

python -m clip2md --file examples/lazy.html --stats  # Lake 和 Trail，2 images

# 4. 发布闸门（和 CI 跑同一份脚本）
powershell -NoProfile -ExecutionPolicy Bypass -File .github\gate.ps1 -RepoPath . -ForRelease
```

预期：测试输出 `OK`，闸门 `0 fail`。改 `.github/gate.ps1` 是白改——它由
`_factory/gate.ps1` 同步生成，要改就改产线那份再同步。

## 不要动的地方

| 位置 | 原因 |
|---|---|
| `.github/gate.ps1`、`.github/workflows/gate.yml` | 由 `_factory/sync-gate.ps1` 生成，手改会被下次同步覆盖 |
| `clip2md/converter.py` 的 `SKIP_TAGS` | 少一个标签，导航栏/脚本就会漏进 Markdown；改动要有测试 |
| CLI 的退出码 | `0/1/2` 已被 README 和测试固定，脚本依赖它 |

## 已知限制

- 不执行 JavaScript：动态渲染的页面要先另存 HTML 或复制渲染后的 DOM
- 表格合并单元格（colspan/rowspan）会被拉平成普通网格
- 只认 `<b>/<strong>/<i>/<em>`，CSS 写的粗体不算
- 剪贴板入口仅 Windows；文件与 stdin 跨平台
- 无脚注/定义列表/数学公式的 Markdown 化，按纯文本保留

## 提交前

- 不要提交 `__pycache__/`、`*.pyc`、`out.md` 这类本地产物
- 改行为要更新 `CHANGELOG.md`
- 发版：打 `v*` tag，CI 自动构建并发布到 Release
- 推送前跑上面的闸门命令