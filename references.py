"""Build inline citation previews from the archive."""

import hashlib
import json
import math
import re
from html import escape
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from bs4 import BeautifulSoup


def write_reference_assets(output_dir: Path) -> str:
    """Give each asset a new URL when its contents change."""
    output_dir.mkdir(parents=True, exist_ok=True)
    urls = {}
    for suffix in ("css", "js"):
        name = f"references.{suffix}"
        data = (Path(__file__).parent / "assets" / name).read_bytes()
        (output_dir / name).write_bytes(data)
        urls[suffix] = f"./{name}?v={hashlib.sha256(data).hexdigest()[:12]}"
    return (
        f'<link rel="stylesheet" href="{urls["css"]}">'
        f'<script src="{urls["js"]}" defer></script>'
    )


def plain_text(html: str) -> str:
    return BeautifulSoup(html, "html.parser").get_text(" ", strip=True)


def archive_id(url: str) -> str | None:
    """Resolve direct, redirected and already rewritten links to an archive ID."""
    parsed = urlsplit(url)
    if parsed.hostname == "link.zhihu.com":
        parsed = urlsplit(parse_qs(parsed.query).get("target", [""])[0])
    if parsed.hostname in ("zhuanlan.zhihu.com", "www.zhihu.com"):
        match = re.fullmatch(r"/(?:p|question/\d+/answer|answer)/(\d+)/?", parsed.path)
    elif parsed.hostname == "l-m-sherlock.github.io":
        match = re.fullmatch(r"/ZhiHuArchive/(\d+)\.html", parsed.path)
    elif not parsed.netloc and not parsed.scheme:
        match = re.fullmatch(r"(?:\./)?(\d+)\.html", parsed.path)
    else:
        return None
    return match[1] if match else None


def citation_context(node) -> str:
    block = node.find_parent(["p", "li", "blockquote", "figcaption", "td", "h2", "h3"])
    if not block:
        return ""
    text = " ".join(block.get_text().split())
    label = " ".join(node.get_text().split())
    position = max(0, text.find(label))
    start = max(0, min(position - 45, len(text) - 110))
    end = start + 110
    excerpt = re.sub(r"\[\d+\]", "", text[start:end]).strip()
    return ("…" if start else "") + excerpt + ("…" if end < len(text) else "")


class References:
    def __init__(self, root: Path):
        self.root = root
        self.previews = {}
        self.incoming = {}
        self.created = {}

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

        return self.index_page(stem, data, data["content"])

    def index_page(self, stem: str, data: dict, content: str) -> dict:
        body = BeautifulSoup(content, "html.parser")
        self.created[stem] = data.get("created") or data.get("created_time") or 0
        for node in body.select("a[href], sup[data-numero][data-url]"):
            url = node.get("href") if node.name == "a" else node["data-url"]
            target = archive_id(url)
            if not target or target == stem:
                continue
            sources = self.incoming.setdefault(target, {})
            if stem not in sources or not sources[stem]:
                sources[stem] = citation_context(node)

        for note in body.select("sup[data-numero]"):
            note.decompose()
        text = body.get_text(" ", strip=True)
        chars = len("".join(text.split()))
        excerpt = plain_text(data.get("excerpt") or "") or text
        excerpt = " ".join(excerpt.split())
        if len(excerpt) > 180:
            excerpt = excerpt[:179].rstrip("，。；、 ") + "…"
        self.previews[stem] = {
            "title": plain_text(data.get("title") or data["question"]["title"]),
            "author": data["author"]["name"],
            "votes": data["voteup_count"],
            "minutes": max(1, math.ceil(chars / 500)),
            "excerpt": excerpt,
        }

        return self.previews[stem]

    def backlinks(self, stem: str) -> str:
        sources = self.incoming.get(stem)
        if not sources:
            return ""
        cards = []
        for source in sorted(
            sources, key=lambda key: (self.created[key], key), reverse=True
        ):
            info = self.previews[source]
            title = info["title"]
            context = sources[source]
            if not context or context == self.previews[stem]["title"]:
                context = info["excerpt"][:110]
            cards.append(
                f'<a class="backlink" href="./{source}.html" data-title="{escape(title)}"'
                f' data-author="{escape(info["author"])}" data-votes="{info["votes"]}"'
                f' data-minutes="{info["minutes"]}" data-excerpt="{escape(context)}">'
                f"<div><strong>{escape(title)}</strong></div><span>{escape(context)}</span></a>"
            )
        more = ""
        if len(cards) > 6:
            more = (
                f"<details><summary>其余 {len(cards) - 6} 篇</summary>"
                f'<div class="backlink-grid">{"".join(cards[6:])}</div></details>'
            )
        return (
            '<aside class="backlinks" id="backlinks" data-pagefind-ignore>'
            f"<h2>引用本文的内容 <span>{len(cards)}</span></h2>"
            f'<div class="backlink-grid">{"".join(cards[:6])}</div>{more}</aside>'
        )

    def link(self, url: str, is_rss: bool) -> str:
        if not url:
            return ""
        parsed = urlsplit(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return ""
        attrs = ""
        label = url
        target = archive_id(url)
        if target and not is_rss:
            preview = self.preview(target)
            if preview:
                url = f"./{target}.html"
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
