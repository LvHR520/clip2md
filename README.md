# clip2md

**English:** Convert HTML to Markdown offline and keep lazy-loaded image links from WeChat and Substack.

> 将网页正文转成 Markdown，保留微信和 Substack 文章中的懒加载图片链接。

![Two lazy image links recovered from saved HTML](docs/lazy.gif)

```sh
git clone https://github.com/LvHR520/clip2md.git
cd clip2md
python -m clip2md --file examples/lazy.html
```

## Quick facts

| | |
|---|---|
| What | HTML → Markdown that reads like a person wrote it |
| Input | Windows clipboard, `--file page.html`, or stdin (`Get-Clipboard -Raw \| clip2md -`) |
| Output | stdout, or `--out page.md`; `--stats` prints what was kept and dropped |
| Needs | Python 3.8+, zero dependencies (standard library only) |
| Exit code | `0` converted, `1` nothing to convert, `2` bad input |
| Install | `python -m clip2md` runs from a clone; `pip install .` adds the `clip2md` command |

![Full page conversion](docs/demo.gif)

## Quick start

```powershell
git clone https://github.com/LvHR520/clip2md.git
cd clip2md

python -m clip2md --file examples/demo-page.html --stats
Get-Clipboard -Raw | python -m clip2md - --out notes.md
```

## 网页转 Markdown 时保留懒加载图片

保存文章后，图片地址可能藏在自定义属性里。运行上面的示例，正文中应出现
Lake 和 Trail 两个图片链接。普通 src 优先。缺失、为空或为 data: 占位图时，
依次尝试 data-src、data-original、data-lazy-src 和 data-attrs JSON 的 src。
相对地址可配合 `--base-url https://example.org/`。用 `--no-images` 可跳过图片。

### 已知限制

只保留链接，不下载图片。示例域名仅演示转换。无法识别外链占位图、仅有 srcset 的图片
或需要脚本生成的地址。打开 Markdown 时，阅读器可能联网加载图片。

A normal src wins. For absent, blank or data URI sources, the converter checks
`data-src`, `data-original`, `data-lazy-src`, then the JSON `src` in `data-attrs`.
It writes links only. Remote placeholders and srcset-only images are outside this fallback.


## Why this exists

Copying from a browser and pasting into a Markdown file gives you one of two
things: the formatting is gone, or the whole page comes along — nav bar, cookie
banner, footer, `window.dataLayer`. Every fix is a detour through DevTools or a
web service that wants an account.

`clip2md` reads the HTML you already have and writes the part you wanted:
headings, paragraphs, lists, tables, code and quotes, with links and images
resolved against the page's base URL. Page furniture is dropped on purpose.

## Usage

### A file

````console
$ python -m clip2md --file examples/demo-page.html --stats --base-url https://example.com
# v2.4 release notes

The **big one**: `--fast` is on by default now. Numbers are in the [benchmarks](https://example.com/docs/speed).

- Faster cold start
- New config key `cache.ttl`

| Platform | Status |
| --- | --- |
| Windows | stable |

```bash
clip2md --file page.html --out page.md
```

> Old flags keep working until v3.
clip2md 0.1.0   985 chars in -> 330 out (-66%)
kept: 1 headings, 1 links, 1 tables, 1 code blocks, 2 list items
dropped page furniture: footer, head, nav
````

### The clipboard

```powershell
# Copy a rendered page (Ctrl+A, Ctrl+C in the browser), then:
python -m clip2md --out page.md
```

On a machine where the clipboard is not reachable, the same conversion works
from a file or from stdin, so scripts and CI never depend on a desktop session.

### A pipe

```bash
curl -s https://example.com/post | python -m clip2md - --base-url https://example.com/ --out post.md
```

### Options

| Flag | What it does |
|---|---|
| `-f`, `--file PATH` | Read this HTML file |
| `-o`, `--out PATH` | Write Markdown here instead of stdout |
| `-c`, `--clipboard` | Read the Windows clipboard |
| `--base-url URL` | Resolve relative links and images against this URL |
| `--no-links` | Keep link text, drop the URLs |
| `--no-images` | Drop images |
| `--full` | Convert the whole page instead of just `<main>` / `<article>` |
| `--stats` | Print a one-line summary (input size, output size, what was kept/dropped) |

By default only the first `<main>` or `<article>` is converted. That single rule
removes most sidebars and headers without a list of site-specific selectors.

## What it won't do

| Limit | Why |
|---|---|
| JavaScript-rendered content | It reads HTML, it does not run a browser. Use "Save page as" or copy the rendered DOM first. |
| `colspan` / `rowspan` | Markdown tables have no merged cells; the grid is flattened. |
| CSS-only emphasis | Bold/italic are read from `<b>`/`<strong>`/`<i>`/`<em>`, not from `font-weight: bold`. |
| Footnotes, definition lists, math | Kept as plain text, not converted to Markdown syntax. |
| Clipboard outside Windows | `--file` and stdin work everywhere; the clipboard path is Windows-only. |

Markdown output is UTF-8. On Windows the CLI forces UTF-8 on stdout so Chinese
text and typographic punctuation survive a pipe into another program.

## Development

```powershell
python -m unittest discover -s tests      # 52 tests, standard library only
python -m clip2md --file examples/article.html --stats
```

The converter is one file (`clip2md/converter.py`) built on `html.parser`: a
small tree first, then a renderer. Regex-stripping HTML looks shorter until the
first `<pre>` block, so this does not do that.

## License

[MIT](LICENSE)