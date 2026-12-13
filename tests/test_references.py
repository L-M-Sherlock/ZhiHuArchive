import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from bs4 import BeautifulSoup

from references import References


class TestReferences(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.refs = References(root)
        for kind, stem, title in (
            ("article", "10", {"title": '标题 "引号"'}),
            ("answer", "11", {"question": {"title": "问题"}}),
        ):
            (root / kind).mkdir()
            data = {
                **title,
                "author": {"name": "A & B"},
                "voteup_count": 0,
                "content": '<p>内容<sup data-numero="2">[2]</sup></p>',
            }
            (root / kind / f"{stem}.json").write_text(json.dumps(data))

    def test_archived_targets(self):
        for url, stem, title in (
            ("https://zhuanlan.zhihu.com/p/10?x=1", "10", '标题 "引号"'),
            ("https://www.zhihu.com/question/3/answer/11#top", "11", "问题"),
            ("https://l-m-sherlock.github.io/ZhiHuArchive/11.html", "11", "问题"),
        ):
            with self.subTest(url=url):
                content = f'<sup data-numero="124" data-url="{url}">[124]</sup>'
                section = BeautifulSoup(self.refs.section(content), "html.parser")
                link = section.select_one("#ref-124 a")
                self.assertEqual(link["href"], f"./{stem}.html")
                self.assertEqual(link["data-title"], title)
                self.assertEqual(link["data-excerpt"], "内容")
                self.assertEqual(link["data-author"], "A & B")
                self.assertEqual(link["data-votes"], "0")
                self.assertEqual(link["data-minutes"], "1")
                rss = self.refs.section(content, is_rss=True)
                self.assertNotIn("data-excerpt", rss)
                self.assertIn(url, rss)

    def test_plain_notes_external_links_and_repeated_numbers(self):
        note = '<sup data-numero="2" data-text="&lt;img&gt;">[2]</sup>'
        content = (
            '<sup data-numero="10" data-url="https://example.org/p/10">[10]</sup>'
            + note * 2
            + '<sup data-numero="4" data-url="https://zhuanlan.zhihu.com/p/99">[4]</sup>'
            + '<sup data-numero="5" data-text="注" data-url="javascript:void(0)">[5]</sup>'
        )
        section = BeautifulSoup(self.refs.section(content), "html.parser")
        self.assertEqual(
            [row["id"] for row in section.select("span")],
            ["ref-2", "ref-4", "ref-5", "ref-10"],
        )
        self.assertIsNone(section.img)
        self.assertIn("<img>", section.get_text())
        self.assertEqual(
            [a["href"] for a in section.select("a")],
            ["https://zhuanlan.zhihu.com/p/99", "https://example.org/p/10"],
        )
        self.assertEqual(self.refs.section("x<sup>2</sup>"), "")

    @unittest.skipUnless(shutil.which("node"), "Node is unavailable")
    def test_script_syntax(self):
        subprocess.run(["node", "--check", "assets/references.js"], check=True)
