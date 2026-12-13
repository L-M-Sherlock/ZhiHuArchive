"""After rendering, run with uv run --with playwright python tests/test_reading_stack.py."""

import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

try:
    from playwright.sync_api import expect, sync_playwright
except ImportError:
    sync_playwright = None


@unittest.skipUnless(
    sync_playwright and Path("html/559705516.html").exists(),
    "Needs Playwright and rendered pages",
)
class TestReadingStack(unittest.TestCase):
    def setUp(self):
        # Serve the generated archive without contacting image hosts or comment widgets.
        def serve(route):
            url = urlsplit(route.request.url)
            path = Path("html") / Path(url.path).name
            if url.hostname == "archive.test" and path.is_file():
                route.fulfill(path=path)
            else:
                route.abort()

        pw = sync_playwright().start()
        self.addCleanup(pw.stop)
        browser = pw.chromium.launch(channel="chrome")
        self.addCleanup(browser.close)
        self.page = browser.new_page(
            viewport={"width": 1400, "height": 820}, reduced_motion="reduce"
        )
        self.page.route("**/*", serve)

    @unittest.skipUnless(Path("html/index.html").exists(), "Run summary.py first")
    def test_index_preview_after_switching_and_sorting(self):
        page = self.page
        page.goto("http://archive.test/index.html")
        for selector in ("#articles-list", "#answers-list"):
            if selector == "#answers-list":
                page.locator(".tab-button").last.click()
                page.locator('[data-sort-by="created"]').click()
            link = page.locator(selector + " .item a").first
            link.hover()
            card = page.locator("#ref-preview")
            expect(card.locator("article")).to_be_visible()
            expect(card.locator(".ref-read")).to_have_attribute(
                "href", link.get_attribute("href")
            )
            expect(card.locator(".ref-meta")).to_contain_text("分钟")
            expect(link).to_have_attribute("target", "_blank")
            page.keyboard.press("Escape")
            expect(card).to_have_count(0)

    def test_backlinks_with_stale_unversioned_styles(self):
        page = self.page
        page.route(
            "**/references.css",
            lambda route: route.fulfill(body="", content_type="text/css"),
        )
        page.goto("http://archive.test/304193622.html#backlinks")
        grid = page.locator("#backlinks .backlink-grid").first
        expect(grid).to_have_css("display", "grid")
        expect(grid.locator(".backlink").first).to_have_css("display", "block")
        self.assertEqual(
            len(
                grid.evaluate(
                    "el => getComputedStyle(el).gridTemplateColumns.split(' ')"
                )
            ),
            2,
        )
        page.set_viewport_size({"width": 390, "height": 820})
        self.assertEqual(
            len(
                grid.evaluate(
                    "el => getComputedStyle(el).gridTemplateColumns.split(' ')"
                )
            ),
            1,
        )

    def test_backlinks_open_citing_page(self):
        page = self.page
        page.goto("http://archive.test/627555200.html#backlinks")
        block = page.locator("#backlinks")
        expect(block.locator("a:visible")).to_have_count(6)
        block.locator("summary").click()
        expect(block.locator("details a").first).to_be_visible()
        link = block.locator("a").first
        title = link.locator("strong").inner_text()
        link.hover()
        expect(page.locator("#ref-preview .ref-title")).to_have_text(title)
        link.click()
        expect(page.locator(".ref-pane .ref-title")).to_have_text(title)
        expect(page.locator(".ref-pane article")).to_be_visible()

    def test_full_note_precedes_target_article(self):
        page = self.page
        page.goto("http://archive.test/2113333881961239035.html#note-5")
        page.locator("#note-5").hover()
        note = page.locator('sup[data-numero="5"]').first.get_attribute("data-text")
        expect(page.locator("#ref-preview article")).to_be_visible()
        expect(page.locator("#ref-preview .ref-note:first-child")).to_have_text(note)
        expect(page.locator("#ref-preview .ref-title")).to_have_text(
            "我们应如何评判研究？"
        )

    def test_nested_preview_preserves_parent_scroll(self):
        page = self.page
        page.goto("http://archive.test/627555200.html#note-5")
        page.locator("#note-5").hover()
        outer = page.locator("#ref-preview")
        expect(outer.locator(".ref-note")).to_have_count(0)
        marker = outer.locator('sup[data-numero="1"] .ref-trigger')
        marker.hover()
        scroll = outer.locator(".ref-content").evaluate("el => el.scrollTop")
        self.assertGreater(scroll, 0)
        inner = page.locator("#ref-preview-1")
        expect(inner.locator(".ref-title")).to_have_text("概念图")
        expect(inner.locator("article")).to_be_visible()
        inner.locator(".ref-title").hover()
        page.keyboard.press("Escape")
        expect(inner).to_have_count(0)
        expect(outer).to_be_visible()
        self.assertEqual(
            outer.locator(".ref-content").evaluate("el => el.scrollTop"), scroll
        )
        page.keyboard.press("Escape")
        expect(outer).to_have_count(0)

    def test_four_columns_and_history(self):
        page = self.page
        page.goto("http://archive.test/559705516.html#note-124")
        marker = page.locator("#note-124")
        marker.hover()
        expect(page.locator(".ref-preview article")).to_contain_text("全民基本收入")
        marker.click()
        panes = page.locator(".ref-pane")
        for _ in range(2):
            panes.last.locator(".ref-trigger").first.click()
        ids = parse_qs(urlsplit(page.url).query)["stackedNotes"]
        self.assertEqual(ids, ["554209162", "450093869", "563438547"])
        expect(panes).to_have_count(3)
        expect(page.locator(".ref-spine:visible")).to_have_count(2)
        page.locator(".ref-spine").first.click()
        expect(page.locator(".ref-spine.right:visible")).to_have_count(2)
        page.locator(".ref-spine").last.click()
        expect(page.locator(".ref-spine").first).to_be_visible()
        page.go_back()
        expect(panes).to_have_count(2)
        page.go_forward()
        expect(panes).to_have_count(3)
        page.reload()
        expect(page.locator(".ref-pane article")).to_have_count(3)
        expect(panes.last.locator(".ref-title")).to_have_text("记忆召回")
        page.set_viewport_size({"width": 390, "height": 820})
        expect(panes.last).to_be_in_viewport()
        panes.last.locator(".ref-toolbar button").click()
        expect(panes.last.locator(".ref-title")).to_have_text("创造力")


if __name__ == "__main__":
    unittest.main()
