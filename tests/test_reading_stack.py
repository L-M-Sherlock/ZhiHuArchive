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
    def test_four_columns_and_history(self):
        # Serve the generated archive without contacting image hosts or comment widgets.
        def serve(route):
            url = urlsplit(route.request.url)
            path = Path("html") / Path(url.path).name
            if url.hostname == "archive.test" and path.is_file():
                route.fulfill(path=path)
            else:
                route.abort()

        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome")
            page = browser.new_page(
                viewport={"width": 1400, "height": 820}, reduced_motion="reduce"
            )
            page.route("**/*", serve)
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
            browser.close()


if __name__ == "__main__":
    unittest.main()
