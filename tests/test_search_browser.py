"""Run after summary.py with uv run --with playwright python tests/test_search_browser.py."""

import gzip
import json
import re
import unittest
from pathlib import Path
from urllib.parse import urlsplit

try:
    from playwright.sync_api import expect, sync_playwright
except ImportError:
    sync_playwright = None


@unittest.skipUnless(
    sync_playwright and Path("html/search").is_dir(),
    "Needs Playwright and a built index",
)
class TestSearchBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        cls.browser = pw.chromium.launch(channel="chrome")
        cls.addClassCleanup(cls.browser.close)
        original = Path("html/search-index.json").read_bytes()
        cls.docs = json.loads(original)
        cls.index_budget = len(gzip.compress(original, compresslevel=6)) // 10

    def setUp(self):
        self.page = self.browser.new_page()
        self.addCleanup(self.page.close)
        self.requests = []
        self.page.route("**/*", self.serve)
        self.page.goto("http://archive.test/ZhiHuArchive/index.html")
        self.input = self.page.locator("#search-input")
        self.meta = self.page.locator("#search-meta")
        self.links = self.page.locator(".search-result-title a")

    def serve(self, route):
        url = urlsplit(route.request.url)
        if url.hostname != "archive.test" or not url.path.startswith("/ZhiHuArchive/"):
            return route.abort()
        resource = url.path.removeprefix("/ZhiHuArchive/")
        self.requests.append(resource)
        path = Path("html") / resource
        if path.is_file():
            return route.fulfill(path=path)
        return route.fulfill(status=404, body="")

    def search(self, query):
        self.input.fill(query)
        self.input.press("Enter")
        expect(self.meta).to_contain_text(f"“{query}”")

    def test_exact_search_and_order_after_sorting(self):
        self.page.locator(".tab-button").last.click()
        self.page.locator('[data-sort-by="created"]').click()
        for query in (
            "更绿",
            "概念图",
            "Anki",
            "习得性 无助",
            "AI 辅助 学习",
            "的",
            "C++",
            "没这个结果zzz420",
        ):
            with self.subTest(query=query):
                terms = query.lower().split()
                matched = []
                for doc in self.docs:
                    title = doc["title"].lower()
                    text = " ".join((title, doc["excerpt"], doc["content"])).lower()
                    if all(term in text for term in terms):
                        rank = 100 * (query.lower() in title)
                        rank += sum(20 if term in title else 4 for term in terms)
                        matched.append((rank, doc["created"], doc["url"]))
                matched.sort(key=lambda row: row[:2], reverse=True)
                before = len(self.requests)
                self.search(query)
                downloads = [
                    path
                    for path in self.requests[before:]
                    if path.startswith("search/")
                ]
                self.assertNotIn("search-index.json", self.requests)
                self.assertLess(
                    sum(
                        len(
                            gzip.compress(
                                (Path("html") / path).read_bytes(), compresslevel=6
                            )
                        )
                        for path in downloads
                    ),
                    self.index_budget,
                )
                expected = [url for _, _, url in matched[:10]]
                urls = self.links.evaluate_all(
                    "els => els.map(el => el.getAttribute('href'))"
                )
                self.assertEqual(urls, expected)
                if matched:
                    expect(self.meta).to_contain_text(f"找到 {len(matched)} 个")
                else:
                    expect(self.meta).to_contain_text("没有找到")

    def test_load_only_required_data_and_reuse(self):
        self.assertFalse(any("search" in path for path in self.requests))
        self.search("更绿")
        expect(self.page.locator(".search-result-excerpt mark").first).to_have_text(
            "更绿"
        )
        paths = [name for name in self.requests if name.startswith("search/")]
        self.assertEqual(len(paths), 2)
        self.assertEqual(sum(name.startswith("search/docs/") for name in paths), 1)
        self.assertNotIn("search-index.json", self.requests)
        self.assertNotIn("segmentit.js", self.requests)
        self.input.clear()
        before = len(self.requests)
        self.search("更绿")
        expect(self.links).to_have_count(1)
        self.assertEqual(len(self.requests), before)
        self.search("学习")
        expect(self.links).to_have_count(10)
        self.page.locator("#search-more").click()
        expect(self.links).to_have_count(20)
        self.links.first.hover()
        expect(self.page.locator(".ref-preview article")).to_be_visible()

    def test_retry_snippet_without_refetching_index(self):
        self.page.route("**/search/docs/*.json*", lambda route: route.abort(), times=1)
        self.search("更绿")
        expect(self.links).to_have_count(1)
        excerpt = self.page.locator(".search-result-excerpt")
        excerpt.get_by_text("重试").click()
        expect(excerpt).to_contain_text("更绿")
        self.assertEqual(
            sum(bool(re.fullmatch(r"search/\d+.json", name)) for name in self.requests),
            1,
        )

    def test_ime_composition_and_empty_input_do_not_fetch(self):
        self.input.dispatch_event("compositionstart")
        self.input.evaluate("""el => {
            el.value = "xue";
            el.dispatchEvent(new InputEvent("input", {isComposing: true, bubbles: true}));
        }""")
        self.page.wait_for_timeout(200)
        self.assertFalse(any(path.startswith("search/") for path in self.requests))
        self.input.evaluate("el => { el.value = '学习'; }")
        self.input.dispatch_event("compositionend")
        expect(self.links).to_have_count(10)
        self.input.clear()
        expect(self.links).to_have_count(0)
        expect(self.meta).to_be_empty()

    def test_version_mismatch_cannot_return_wrong_documents(self):
        self.page.route(
            "**/search/*.json*", lambda route: route.fulfill(json=["stale", {}])
        )
        self.input.fill("学习")
        expect(self.meta).to_contain_text("索引已更新")
        expect(self.links).to_have_count(0)

    def test_phrase_and_snippet(self):
        self.search('"spaced repetition"')
        expect(self.page.locator(".search-result-excerpt mark").first).to_have_text(
            re.compile("spaced repetition", re.I)
        )
        self.search('"虚幻彼岸的草总是显得更绿"')
        expect(self.links).to_have_count(1)
        expect(self.page.locator(".search-result-excerpt")).to_contain_text("更绿")

    def test_failed_shard_is_retryable_and_stale_results_are_ignored(self):
        self.page.route("**/search/*.json*", lambda route: route.abort(), times=1)
        self.input.fill("更绿")
        self.meta.get_by_text("重试").click()
        expect(self.links).to_have_count(1)
        held = []
        self.page.route("**/search/*.json*", lambda route: held.append(route), times=1)
        with self.page.expect_request("**/search/*.json*"):
            self.input.fill("学习")
        self.search("更绿")
        with self.page.expect_response("**/search/*.json*"):
            held[0].fallback()
        expect(self.meta).to_contain_text("更绿")
        expect(self.links).to_have_count(1)


if __name__ == "__main__":
    unittest.main()
