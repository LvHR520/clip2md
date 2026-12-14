import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from clip2md import convert  # noqa: E402
from clip2md.converter import parse_html  # noqa: E402


def md(html, **kwargs):
    return convert(html, **kwargs)[0]


class TestInline(unittest.TestCase):
    def test_bold_italic_code(self):
        out = md("<p><b>bold</b> and <i>italic</i> and <code>x = 1</code></p>")
        self.assertEqual(out, "**bold** and *italic* and `x = 1`")

    def test_emphasis_spaces_stay_outside_markers(self):
        self.assertEqual(md("<p>a<b> b </b>c</p>"), "a **b** c")

    def test_code_span_with_backtick(self):
        self.assertEqual(md("<p><code>a`b</code></p>"), "``a`b``")

    def test_hard_break(self):
        self.assertEqual(md("<p>one<br>two</p>"), "one\\\ntwo")

    def test_entities_decoded(self):
        self.assertEqual(md("<p>5 &lt; 6 &amp;&amp; 7 &gt; 6</p>"), "5 < 6 && 7 > 6")


class TestNoise(unittest.TestCase):
    def test_script_style_nav_footer_dropped(self):
        html = ("<body><nav>menu</nav><script>x()</script>"
                "<p>keep me</p><style>p{}</style><footer>bye</footer></body>")
        self.assertEqual(md(html), "keep me")

    def test_main_is_preferred_over_siblings(self):
        html = ("<body><section><p>sidebar text</p></section>"
                "<main><p>article text</p></main></body>")
        self.assertEqual(md(html), "article text")

    def test_full_keeps_everything_readable(self):
        html = ("<body><section><p>sidebar text</p></section>"
                "<main><p>article text</p></main></body>")
        out = md(html, full=True)
        self.assertIn("sidebar text", out)
        self.assertIn("article text", out)

    def test_role_navigation_dropped(self):
        html = '<body><div role="navigation"><p>menu</p></div><p>body</p></body>'
        self.assertEqual(md(html), "body")


class TestLinksImages(unittest.TestCase):
    def test_absolute_link(self):
        self.assertEqual(md('<p><a href="https://x.test/a">A</a></p>'),
                         "[A](https://x.test/a)")

    def test_relative_link_needs_base_url(self):
        html = '<p><a href="docs/x.html">X</a></p>'
        self.assertEqual(md(html), "[X](docs/x.html)")
        self.assertEqual(md(html, base_url="https://x.test/guide/"),
                         "[X](https://x.test/guide/docs/x.html)")

    def test_javascript_and_anchor_links_keep_text(self):
        self.assertEqual(md('<p><a href="javascript:void(0)">A</a></p>'), "A")
        self.assertEqual(md('<p><a href="#top">Top</a></p>'), "Top")

    def test_no_links_option(self):
        self.assertEqual(md('<p><a href="https://x.test">A</a></p>', links=False), "A")

    def test_image(self):
        self.assertEqual(md('<p><img src="a.png" alt="A"></p>'), "![A](a.png)")

    def test_no_images_option(self):
        self.assertEqual(md('<p><img src="a.png" alt="A"></p>', images=False), "")

    def test_data_uri_image_dropped(self):
        self.assertEqual(md('<p><img src="data:image/png;base64,AAAA" alt="A"></p>'), "")


class TestLists(unittest.TestCase):
    def test_unordered(self):
        self.assertEqual(md("<ul><li>a</li><li>b</li></ul>"), "- a\n- b")

    def test_nested(self):
        out = md("<ul><li>a<ul><li>a1</li></ul></li><li>b</li></ul>")
        self.assertEqual(out, "- a\n  - a1\n- b")

    def test_ordered_with_start(self):
        self.assertEqual(md('<ol start="3"><li>c</li><li>d</li></ol>'), "3. c\n4. d")

    def test_unclosed_li(self):
        self.assertEqual(md("<ul><li>a<li>b</ul>"), "- a\n- b")


class TestTable(unittest.TestCase):
    def test_alignment_and_header(self):
        html = ("<table><tr><th>L</th><th align='center'>C</th><th align='right'>R</th></tr>"
                "<tr><td>1</td><td>2</td><td>3</td></tr></table>")
        self.assertEqual(
            md(html),
            "| L | C | R |\n| --- | :-: | --: |\n| 1 | 2 | 3 |",
        )

    def test_pipe_escaped(self):
        self.assertEqual(md("<table><tr><th>a|b</th></tr><tr><td>c</td></tr></table>"),
                         "| a\\|b |\n| --- |\n| c |")


class TestCodeBlock(unittest.TestCase):
    def test_language_from_class(self):
        out = md('<pre><code class="language-js">let x = 1;</code></pre>')
        self.assertEqual(out, "```js\nlet x = 1;\n```")

    def test_whitespace_preserved(self):
        out = md("<pre>def f():\n    return 1</pre>")
        self.assertEqual(out, "```\ndef f():\n    return 1\n```")

    def test_fence_longer_than_content(self):
        out = md("<pre>```\ninner\n```</pre>")
        self.assertIn("````", out)
        self.assertIn("inner", out)


class TestBlocks(unittest.TestCase):
    def test_headings(self):
        self.assertEqual(md("<h2>Hi</h2><h6>Low</h6>"), "## Hi\n\n###### Low")

    def test_blockquote(self):
        self.assertEqual(md("<blockquote><p>a</p><p>b</p></blockquote>"),
                         "> a\n>\n> b")

    def test_hr(self):
        self.assertEqual(md("<p>a</p><hr><p>b</p>"), "a\n\n---\n\nb")

    def test_blank_lines_collapsed(self):
        out = md("<p>a</p><div><div><p>b</p></div></div>")
        self.assertEqual(out, "a\n\nb")


class TestStats(unittest.TestCase):
    def test_counts(self):
        html = ("<h1>T</h1><p><a href='https://x.test'>L</a>"
                "<img src='i.png' alt=''></p>"
                "<ul><li>i</li></ul><table><tr><th>h</th></tr></table>"
                "<pre><code>x</code></pre>")
        text, stats = convert(html)
        self.assertEqual(stats.headings, 1)
        self.assertEqual(stats.links, 1)
        self.assertEqual(stats.images, 1)
        self.assertEqual(stats.list_items, 1)
        self.assertEqual(stats.tables, 1)
        self.assertEqual(stats.code_blocks, 1)
        self.assertEqual(stats.chars_in, len(html))
        self.assertEqual(stats.chars_out, len(text))

    def test_noise_reported_even_outside_main(self):
        html = ("<body><nav>m</nav><main><p>text</p></main>"
                "<footer>f</footer></body>")
        _, stats = convert(html)
        self.assertIn("nav", stats.noise)
        self.assertIn("footer", stats.noise)


class TestParser(unittest.TestCase):
    def test_unclosed_paragraph(self):
        self.assertEqual(md("<body><p>a<p>b</body>"), "a\n\nb")

    def test_stray_close_tag_ignored(self):
        self.assertEqual(md("<body></div><p>ok</p></body>"), "ok")


if __name__ == "__main__":
    unittest.main()