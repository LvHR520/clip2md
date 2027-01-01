from pathlib import Path
import unittest

from clip2md.converter import convert


class LazyImages(unittest.TestCase):
    def test_article(self):
        page = Path(__file__).resolve().parents[1] / "examples" / "lazy.html"
        text, stats = convert(page.read_text(encoding="utf-8"))
        self.assertEqual(stats.images, 2)
        self.assertIn("![Lake](https://example.org/lake.jpg)", text)
        self.assertIn("![Trail](https://example.org/trail.jpg)", text)

    def test_regular_src_wins(self):
        self.assertEqual(convert('<img src="a" data-src="b">')[0], "![](a)")

    def test_relative_and_priority(self):
        html = '<img src="data:image/gif;base64,AA" data-src="a b" data-original="c">'
        self.assertEqual(convert(html, base_url="https://example.org/")[0],
                         "![](<https://example.org/a b>)")

    def test_fallbacks(self):
        for attr in ("data-original", "data-lazy-src"):
            self.assertEqual(convert('<img data-src=" " %s="x">' % attr)[0], "![](x)")

    def test_disabled(self):
        self.assertEqual(convert('<img data-src="x">', images=False)[1].images, 0)

    def test_parentheses_stay_inside_destination(self):
        self.assertEqual(convert('<img data-src="a)![b](x">')[0], "![](<a)![b](x>)")

    def test_invalid_metadata(self):
        for data in ('{', 'null', '[]', '{"src":12}', '{"src":"data:,"}',
                     '{"src":"javascript:foo"}'):
            with self.subTest(data=data):
                self.assertEqual(convert("<img data-attrs='%s'>" % data)[0], "")
