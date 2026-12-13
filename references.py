"""Build inline citation previews from the archive."""

import json
import math
import re
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

from bs4 import BeautifulSoup


def plain_text(html: str) -> str:
    return BeautifulSoup(html, "html.parser").get_text(" ", strip=True)


class References:
    def __init__(self, root: Path):
        self.root = root
        self.previews = {}

    def preview(self, stem: str) -> dict:
        if stem not in self.previews:
            self.previews[stem] = self._read_preview(stem)
        return self.previews[stem]

    def _read_preview(self, stem: str) -> dict:
        path = self.root / "article" / f"{stem}.json"
        if not path.exists():
            path = self.root / "answer" / f"{stem}.json"
        if not path.exists():
            return {}
        data = json.loads(path.read_text(encoding="utf-8"))
        if "error" in data:
            return {}

        body = BeautifulSoup(data["content"], "html.parser")
        for note in body.select("sup[data-numero]"):
            note.decompose()
        text = body.get_text(" ", strip=True)
        chars = len("".join(text.split()))
        excerpt = plain_text(data.get("excerpt") or "") or text
        excerpt = " ".join(excerpt.split())
        if len(excerpt) > 180:
            excerpt = excerpt[:179].rstrip("，。；、 ") + "…"
        return {
            "title": plain_text(data.get("title") or data["question"]["title"]),
            "author": data["author"]["name"],
            "votes": data["voteup_count"],
            "minutes": max(1, math.ceil(chars / 500)),
            "excerpt": excerpt,
        }

    def link(self, url: str, is_rss: bool) -> str:
        if not url:
            return ""
        parsed = urlsplit(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return ""
        attrs = ""
        label = url
        match = None
        if parsed.hostname in ("zhuanlan.zhihu.com", "www.zhihu.com"):
            match = re.fullmatch(
                r"/(?:p|question/\d+/answer|answer)/(\d+)/?", parsed.path
            )
        elif parsed.hostname == "l-m-sherlock.github.io":
            match = re.fullmatch(r"/ZhiHuArchive/(\d+)\.html", parsed.path)
        if match and not is_rss:
            preview = self.preview(match[1])
            if preview:
                url = f"./{match[1]}.html"
                label = "站内阅读 ↗"
                attrs = "".join(
                    f' data-{key}="{escape(str(value))}"'
                    for key, value in preview.items()
                )
        return (
            f' <a href="{escape(url)}" target="_blank" rel="noopener noreferrer"'
            f"{attrs}>{escape(label)}</a>"
        )

    def section(self, content: str, is_rss: bool = False) -> str:
        if "<sup" not in content:
            return ""
        notes = {}
        for sup in BeautifulSoup(content, "html.parser").select("sup[data-numero]"):
            number = sup["data-numero"]
            text = sup.get("data-text", "").strip()
            url = sup.get("data-url", "").strip()
            if number.isdecimal() and (text or url):
                notes[number] = (text, url)
        if not notes:
            return ""
        rows = []
        for number in sorted(notes, key=int):
            text, url = notes[number]
            row = f"{number}. {escape(text)}{self.link(url, is_rss)}"
            if not is_rss:
                row = f'<span id="ref-{number}">{row}</span>'
            rows.append(row)
        return f"<hr><section data-pagefind-ignore><h2>参考</h2>{'<br>'.join(rows)}</section>"
