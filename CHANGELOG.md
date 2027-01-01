# 更新日志

格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)。
版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## v0.2.0 - 2027-01-01

- 保留微信 data-src 和 Substack data-attrs 等懒加载图片链接，支持相对地址和图片计数。
- 新增双图样例和回归测试。发布工作流在归档前运行测试。

## v0.1.0 - 2026-12-14

### 新增

- `clip2md`：HTML → 干净 Markdown，零第三方依赖（标准库 `html.parser`）
- 三路输入：Windows 剪贴板、`--file`、stdin（`-` 或管道）
- 标题、段落、有序/无序（含嵌套）列表、GFM 表格（含对齐）、代码块（识别
  `language-*`）、引用、链接、图片
- 默认只转第一个 `<main>` / `<article>`；`--full` 转整页
- `--base-url` 解析相对链接与图片；`--no-links` / `--no-images` 精简输出
- `--stats` 输出输入/输出字符数、保留的结构、丢弃的页面噪声
- Windows 下强制 stdout 为 UTF-8，中文与破折号经管道不损坏

### 修复

- 未闭合的 `<p>`/`<li>`/`<td>` 由解析器按浏览器规则补齐，不再吞掉后续内容
- 嵌套列表按父级标记宽度缩进，有序列表里嵌无序列表也能正确渲染

### 已知限制

- 不执行 JavaScript；合并单元格被拉平；CSS 粗体不识别；剪贴板仅 Windows