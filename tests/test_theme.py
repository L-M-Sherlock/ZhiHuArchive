import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from theme import (
    THEME_HEAD_SNIPPET,
    THEME_STORAGE_KEY,
    THEME_SWITCHER_HTML,
    render_theme_css,
    render_theme_js,
    write_theme_assets,
)


class TestTheme(unittest.TestCase):
    def test_head_snippet_and_switcher(self) -> None:
        self.assertIn(THEME_STORAGE_KEY, THEME_HEAD_SNIPPET)
        self.assertIn("./theme.css", THEME_HEAD_SNIPPET)
        self.assertIn("./theme.js", THEME_HEAD_SNIPPET)
        # Ensure render.py's `.replace("    ", "")` won't alter the inline snippet.
        self.assertNotIn("    ", THEME_HEAD_SNIPPET)
        for option in ("auto", "light", "dark"):
            self.assertIn(f'data-theme-option="{option}"', THEME_SWITCHER_HTML)

    def test_theme_css_covers_core_surfaces(self) -> None:
        css = render_theme_css()
        for selector in (
            'html[data-theme="dark"]',
            ".theme-switcher",
            ".yue blockquote",
            ".question-detail-body.is-collapsed::after",
            ".censored",
            ".restored",
            ".locked",
            'img[src*="zhihu.com/equation"]',
        ):
            self.assertIn(selector, css)

    def test_write_theme_assets_and_js_syntax(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir)
            write_theme_assets(out_dir)
            css_file = out_dir / "theme.css"
            js_file = out_dir / "theme.js"
            self.assertTrue(css_file.exists())
            self.assertTrue(js_file.exists())
            self.assertEqual(js_file.read_text(encoding="utf-8"), render_theme_js())

            if shutil.which("node"):
                result = subprocess.run(
                    ["node", "--check", str(js_file)],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
