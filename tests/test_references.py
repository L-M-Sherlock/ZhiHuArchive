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

    def test_backlinks_include_context_and_deduplicate_sources(self):
        self.refs.preview("10")
        self.refs.index_page(
            "11",
            {
                "question": {"title": "一个问题"},
                "author": {"name": "甲"},
                "voteup_count": 1,
                "created_time": 1,
            },
            '<p>论证 &amp; 数据<sup data-numero="1" data-url="https://zhuanlan.zhihu.com/p/10">[1]</sup>。</p>'
            '<p><a href="./10.html">重复链接</a><a href="./11.html">自引</a></p>',
        )
        self.refs.index_page(
            "12",
            {
                "title": "一篇文章",
                "author": {"name": "乙"},
                "voteup_count": 0,
                "created": 2,
            },
            '<p>另一段<a href="https://link.zhihu.com/?target=https%3A%2F%2Fzhuanlan.zhihu.com%2Fp%2F10">上下文</a></p>'
            '<p><a href="https://example.org/p/11">外部地址</a></p>',
        )
        block = BeautifulSoup(self.refs.backlinks("10"), "html.parser")
        self.assertIsNotNone(block.select_one("aside[data-pagefind-ignore]"))
        self.assertEqual(
            [a["href"] for a in block.select("a")], ["./12.html", "./11.html"]
        )
        self.assertEqual(
            [a.get_text() for a in block.select("a span")],
            ["另一段上下文", "论证 & 数据。"],
        )
        self.assertEqual(self.refs.backlinks("11"), "")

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
