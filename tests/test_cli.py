import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from clip2md.cli import main  # noqa: E402


def workdir():
    """A temp dir inside build/.

    On this machine %TEMP% is not writable, so plain mkdtemp() silently falls
    back to the current directory and litters the repo root.
    """
    base = os.path.join(ROOT, "build")
    os.makedirs(base, exist_ok=True)
    return tempfile.mkdtemp(prefix="test-", dir=base)


class TestCliFile(unittest.TestCase):
    def setUp(self):
        self.tmp = workdir()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.page = os.path.join(self.tmp, "page.html")
        with open(self.page, "w", encoding="utf-8") as handle:
            handle.write("<main><h1>Title</h1><p>Hello <b>world</b>.</p></main>")

    def run_main(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_stdout(self):
        code, out, err = self.run_main(["--file", self.page])
        self.assertEqual(code, 0)
        self.assertEqual(out, "# Title\n\nHello **world**.\n")
        self.assertEqual(err, "")

    def test_out_file(self):
        target = os.path.join(self.tmp, "page.md")
        code, out, err = self.run_main(["--file", self.page, "--out", target])
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertIn("wrote", err)
        with open(target, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "# Title\n\nHello **world**.\n")

    def test_stats(self):
        code, out, err = self.run_main(["--file", self.page, "--stats"])
        self.assertEqual(code, 0)
        self.assertIn("chars in", err)
        self.assertIn("1 headings", err)

    def test_missing_file(self):
        code, out, err = self.run_main(["--file", os.path.join(self.tmp, "nope.html")])
        self.assertEqual(code, 2)
        self.assertIn("cannot read", err)

    def test_empty_file(self):
        empty = os.path.join(self.tmp, "empty.html")
        open(empty, "w").close()
        code, out, err = self.run_main(["--file", empty])
        self.assertEqual(code, 1)
        self.assertIn("empty", err)

    def test_script_only_page(self):
        page = os.path.join(self.tmp, "script.html")
        with open(page, "w", encoding="utf-8") as handle:
            handle.write("<body><script>x()</script></body>")
        code, out, err = self.run_main(["--file", page])
        self.assertEqual(code, 1)
        self.assertIn("no readable content", err)

    def test_source_and_file_conflict(self):
        code, out, err = self.run_main([self.page, "--file", self.page])
        self.assertEqual(code, 2)


class TestCliStdin(unittest.TestCase):
    def run_clip(self, args, stdin):
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        return subprocess.run(
            [sys.executable, "-m", "clip2md"] + args,
            cwd=ROOT, input=stdin, text=True, encoding="utf-8",
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
        )

    def test_dash_reads_stdin(self):
        proc = self.run_clip(["-"], "<p>from <i>stdin</i></p>")
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout, "from *stdin*\n")

    def test_pipe_without_dash(self):
        proc = self.run_clip([], "<h2>Piped</h2>")
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout, "## Piped\n")

    def test_version(self):
        proc = self.run_clip(["--version"], "")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("clip2md 0.1.0", proc.stdout)

    def test_help(self):
        proc = self.run_clip(["--help"], "")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("clean Markdown", proc.stdout)


class TestDemoPage(unittest.TestCase):
    def test_demo_page_converts(self):
        path = os.path.join(ROOT, "examples", "demo-page.html")
        with open(path, encoding="utf-8") as handle:
            html = handle.read()
        from clip2md import convert
        text, stats = convert(html, base_url="https://example.com")
        self.assertIn("| Platform | Status |", text)
        self.assertIn("[benchmarks](https://example.com/docs/speed)", text)
        self.assertNotIn("dataLayer", text)
        self.assertNotIn("Example Corp", text)
        self.assertEqual(stats.tables, 1)


if __name__ == "__main__":
    unittest.main()