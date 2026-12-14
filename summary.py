import json
import re
import shutil
from html import escape
from pathlib import Path
from datetime import datetime, timezone

from bs4 import BeautifulSoup

from on_this_day import generate_on_this_day
from references import write_reference_assets
from search_index import SHARD_BITS, write_search_shards
from theme import THEME_HEAD_SNIPPET, THEME_SWITCHER_HTML, write_theme_assets

BASE_URL = "https://l-m-sherlock.github.io/ZhiHuArchive"

# Load censorship data
with open("censorship.json", "r", encoding="utf-8") as f:
    censorship_data = json.load(f)

with open("restorations.json", "r", encoding="utf-8") as f:
    restorations_data = json.load(f)

with open("question_locks.json", "r", encoding="utf-8") as f:
    locked_questions = set(json.load(f))

with open("favorite_counts.json", "r", encoding="utf-8") as f:
    favorite_counts = {path: count for path, (_, count) in json.load(f).items()}

# Collect all articles
articles = []
for file in Path("article").glob("*.json"):
    with open(file, "r", encoding="utf-8") as f:
        data = json.load(f)
        data["file_stem"] = file.stem
        data["favorite_count"] = favorite_counts.get(
            f"/p/{file.stem}", data.get("favlists_count")
        )
        articles.append(data)

# Collect all answers
answers = []
for file in Path("answer").glob("*.json"):
    with open(file, "r", encoding="utf-8") as f:
        try:
            data = json.load(f)
            data["file_stem"] = file.stem
            if "error" in data:
                print(data["error"], file.stem)
                continue
            data["favorite_count"] = favorite_counts.get(f"/answer/{file.stem}")
            answers.append(data)
        except json.JSONDecodeError:
            print(file.stem, "is not a valid json file")

# Preserve vote order for search and use it to break favorite-count ties.
articles.sort(key=lambda x: x["voteup_count"], reverse=True)
answers.sort(key=lambda x: x["voteup_count"], reverse=True)


def favorite_sort_key(item: dict) -> int:
    count = item["favorite_count"]
    return count if count is not None else -1


def favorite_label(count: int | None) -> str:
    return f"{count} 收藏" if count is not None else "收藏数未知"


def html_to_text(value: str) -> str:
    if not value:
        return ""
    text = BeautifulSoup(value, "html.parser").get_text(" ", strip=True)
    return re.sub(r"\s+", " ", text)


def build_search_index(articles: list, answers: list) -> list:
    docs = []
    for article in articles:
        docs.append(
            {
                "id": f"article-{article['file_stem']}",
                "url": f"./{article['file_stem']}.html",
                "title": article.get("title", ""),
                "excerpt": html_to_text(article.get("excerpt", "")),
                "content": html_to_text(article.get("content", "")),
                "image": article.get("image_url", ""),
                "created": article.get("created", 0),
                "type": "article",
            }
        )
    for answer in answers:
        question = answer.get("question", {})
        question_title = question.get("title", "Untitled")
        question_detail = html_to_text(question.get("detail", ""))
        content_text = html_to_text(answer.get("content", ""))
        docs.append(
            {
                "id": f"answer-{answer['file_stem']}",
                "url": f"./{answer['file_stem']}.html",
                "title": question_title,
                "excerpt": html_to_text(answer.get("excerpt", "")),
                "content": f"{question_detail} {content_text}".strip(),
                "image": "",
                "created": answer.get("created_time", 0),
                "type": "answer",
            }
        )
    return docs


search_docs = build_search_index(articles, answers)
search_starts, search_version = write_search_shards(search_docs, Path("html/search"))
search_script = Path("assets/search.js").read_text(encoding="utf-8")


# Generate HTML content with tabs
html_content = (
    """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Thoughts Memo 和 Jarrett Ye 的知乎备份</title>
    <meta property="og:type" content="website">
    <meta property="og:title" content="Thoughts Memo 和 Jarrett Ye 的知乎备份">
    <meta property="og:site_name" content="ZhiHu Archive for Thoughts Memo and Jarrett Ye">
    <meta property="og:url" content="https://l-m-sherlock.github.io/ZhiHuArchive/">
    <meta name="description" property="og:description" content="Thoughts Memo 和 Jarrett Ye 的知乎文章和回答备份目录">
    <meta name="google-site-verification" content="U7ZAFUgGNK60mmMqaRygg5vy-k8pwbPbDFXNjDCu7Xk" />
    <meta property="twitter:card" content="summary">
    <meta name="twitter:title" property="og:title" itemprop="name" content="Thoughts Memo 和 Jarrett Ye 的知乎备份">
    <meta name="twitter:description" property="og:description" itemprop="description" content="Thoughts Memo 和 Jarrett Ye 的知乎文章和回答备份目录">
    <style>
        body { max-width: 800px; margin: 0 auto; padding: 20px; }
        .item { margin: 10px 0; }
        .votes { color: #666; font-size: 0.9em; }
        .created_time { color: #999; font-size: 0.9em; }
        #search { margin: 24px 0 20px; }
        .search-label {
            display: block;
            font-size: 0.95em;
            color: #4b5563;
            margin-bottom: 6px;
        }
        .search-input {
            width: 100%;
            padding: 10px 12px;
            border: 1px solid #e5e7eb;
            border-radius: 10px;
            font-size: 16px;
            outline: none;
            box-sizing: border-box;
        }
        .search-input:focus {
            border-color: #2563eb;
            box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.15);
        }
        .search-helper {
            margin-top: 6px;
            font-size: 0.85em;
            color: #6b7280;
        }
        .search-helper strong {
            color: #374151;
        }
        .search-meta {
            margin-top: 10px;
            font-size: 0.9em;
            color: #374151;
        }
        .search-results {
            list-style: none;
            padding: 0;
            margin: 12px 0 0;
        }
        .search-result {
            display: flex;
            gap: 12px;
            padding: 12px 0;
            border-bottom: 1px solid #f3f4f6;
        }
        .search-result-thumb img {
            width: 64px;
            height: 64px;
            object-fit: cover;
            border-radius: 10px;
        }
        .search-result-title {
            margin: 0 0 6px;
            font-size: 1em;
        }
        .search-result-excerpt {
            margin: 0;
            color: #4b5563;
            font-size: 0.9em;
            line-height: 1.4;
        }
        .search-more {
            margin-top: 12px;
            padding: 8px 14px;
            border: 1px solid #e5e7eb;
            border-radius: 999px;
            background: #fff;
            cursor: pointer;
            font-size: 0.9em;
        }
        .search-more:hover {
            border-color: #cbd5f5;
            background: #f8fafc;
        }
        a {
            color: #2563eb;
            text-decoration: none;
            border-bottom: 1px solid rgba(37, 99, 235, 0.3);
            border-radius: 4px;
            padding: 0 0.1em;
            transition: color 0.2s ease, border-color 0.2s ease, background-color 0.2s ease;
        }
        a:hover,
        a:focus-visible {
            color: #1d4ed8;
            border-bottom-color: rgba(29, 78, 216, 0.6);
            background-color: rgba(37, 99, 235, 0.08);
        }
        a:focus-visible {
            outline: none;
            box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.25);
        }
        .badge-link,
        .badge-link:hover,
        .badge-link:focus-visible {
            border: none;
            padding: 0;
            background: none;
        }
        .badge-link:focus-visible {
            box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.35);
            border-radius: 6px;
        }
        .locked {
            background-color: #dbeafe;
            border-bottom-color: rgba(37, 99, 235, 0.45);
            color: #1e3a5f;
        }
        .censored {
            background-color: #fef08a;
            border-bottom-color: rgba(202, 138, 4, 0.6);
            color: #1f2937;
        }
        .restored {
            background-color: #fed7aa;
            border-bottom-color: rgba(234, 88, 12, 0.65);
            color: #7c2d12;
        }

        /* Tab styles */
        .list-controls {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 10px 16px;
            margin: 16px 0 20px;
        }
        .tabs { margin: 0; }
        .tab-button {
            padding: 10px 20px;
            border: none;
            background: #f0f0f0;
            cursor: pointer;
            font-size: 16px;
        }
        .tab-button.active {
            background: #007bff;
            color: white;
        }
        .sort-controls {
            display: inline-flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 6px;
            font-size: 0.9em;
            color: #4b5563;
        }
        .sort-btn {
            padding: 5px 11px;
            border: 1px solid #d1d5db;
            border-radius: 999px;
            background: #fff;
            color: #374151;
            font-size: 0.92em;
            cursor: pointer;
            transition: border-color 0.15s ease, background-color 0.15s ease, color 0.15s ease;
        }
        .sort-btn:hover {
            border-color: #93c5fd;
            color: #1d4ed8;
            background: #eff6ff;
        }
        .sort-btn.active {
            border-color: #2563eb;
            background: #2563eb;
            color: #fff;
        }
        .sort-divider {
            width: 1px;
            height: 18px;
            background: #d1d5db;
            margin: 0 2px;
        }
        .sort-dir-btn {
            padding: 5px 10px;
            border: 1px solid #cbd5e1;
            border-radius: 8px;
            background: #f1f5f9;
            color: #1f2937;
            font-size: 0.92em;
            font-weight: 500;
            cursor: pointer;
            transition: border-color 0.15s ease, background-color 0.15s ease, color 0.15s ease;
        }
        .sort-dir-btn:hover {
            border-color: #94a3b8;
            background: #e2e8f0;
            color: #111827;
        }
        .tab-content {
            display: none;
        }
        .tab-content.active {
            display: block;
        }
    </style>
    <script>
        function openTab(evt, tabName) {
            var tabContents = document.getElementsByClassName("tab-content");
            for (var i = 0; i < tabContents.length; i++) {
                tabContents[i].classList.remove("active");
            }
            var tabButtons = document.getElementsByClassName("tab-button");
            for (var i = 0; i < tabButtons.length; i++) {
                tabButtons[i].classList.remove("active");
            }
            document.getElementById(tabName).classList.add("active");
            evt.currentTarget.classList.add("active");
            if (window.syncActiveListSort) {
                window.syncActiveListSort();
            }
        }
    </script>
"""
    + f"""    {THEME_HEAD_SNIPPET}
    {write_reference_assets(Path("html"))}
</head>
<body data-pagefind-ignore="all">
    <div class="index-header">
        <h1>Thoughts Memo 和 Jarrett Ye 的知乎备份</h1>
        {THEME_SWITCHER_HTML}
    </div>
    <p>
        <a class="badge-link" href="https://github.com/L-M-Sherlock/ZhiHuArchive" target="_blank" rel="noopener noreferrer">
            <img src="https://img.shields.io/github/stars/L-M-Sherlock/ZhiHuArchive?style=social" alt="GitHub stars">
        </a>
    </p>
    <p>RSS: <a href="./feed.xml" target="_blank" rel="noopener noreferrer">Atom Feed</a></p>
    <p>译文索引：<a href="https://l-m-sherlock.github.io/tm-index/" target="_blank" rel="noopener noreferrer">译文摘要与关键词</a></p>
    <p>NotebookLM 精选笔记：<a href="https://notebooklm.google.com/notebook/dbe190a1-1122-462d-ab4f-40400d9f1d2a" target="_blank" rel="noopener noreferrer">汉化组文章合集</a></p>
    <p>历史上的今天：<a href="./on-this-day.html">查看历年今日发布的文章与回答</a></p>

    <div id="search" data-version="{search_version}" data-shard-bits="{SHARD_BITS}">
        <label class="search-label" for="search-input">站内搜索</label>
        <input id="search-input" class="search-input" type="search" placeholder="搜索文章和回答..." autocapitalize="none" enterkeyhint="search">
        <div class="search-helper">搜索标题和全文。用空格分隔多个关键词（如「习得性 无助」），用英文双引号匹配完整短语。</div>
        <div id="search-meta" class="search-meta" role="status"></div>
        <ol id="search-results" class="search-results"></ol>
        <button id="search-more" class="search-more" type="button" style="display: none;">加载更多结果</button>
    </div>
    <script type="module">{search_script}</script>

    <div class="list-controls">
        <div class="tabs">
            <button class="tab-button active" onclick="openTab(event, 'articles-tab')">文章 ({len(articles)})</button>
            <button class="tab-button" onclick="openTab(event, 'answers-tab')">回答 ({len(answers)})</button>
        </div>
        <div class="sort-controls" role="group" aria-label="列表排序">
            <span>排序：</span>
            <button class="sort-btn active" type="button" data-sort-by="favorites">收藏</button>
            <button class="sort-btn" type="button" data-sort-by="votes">赞同</button>
            <button class="sort-btn" type="button" data-sort-by="created">日期</button>
            <span class="sort-divider" aria-hidden="true"></span>
            <button id="sort-dir-btn" class="sort-dir-btn" type="button" aria-label="切换升序或降序">降序 ↓</button>
        </div>
    </div>

    <div id="articles-tab" class="tab-content active">
        <h2>文章</h2>
        <div id="articles-list" class="item-list">
"""
)

# Add articles
for article in sorted(articles, key=favorite_sort_key, reverse=True):
    url = f"./{article['file_stem']}.html"
    article_path = f"/p/{article['file_stem']}"
    is_censored = censorship_data.get(article_path, False)
    restoration = restorations_data.get(article_path)
    link_classes = " ".join(
        name
        for name, enabled in (
            ("censored", is_censored),
            ("restored", restoration is not None),
        )
        if enabled
    )
    censored_text = " (censored)" if is_censored else ""
    restored_text = f" ({restoration['label']})" if restoration else ""
    fav_attr = "" if article["favorite_count"] is None else str(article["favorite_count"])
    html_content += f"""
        <div class="item" data-start="{search_starts[url]}" data-favorites="{fav_attr}" data-votes="{article['voteup_count']}" data-created="{int(article['created'])}">
            <a href="{url}" class="{link_classes}" target="_blank" rel="noopener noreferrer"><span>{escape(article['title'])}</span>{censored_text}{restored_text}</a>
            <span class="votes">({favorite_label(article['favorite_count'])} · {article['voteup_count']} 赞同)</span>
            <span class="created_time">({datetime.fromtimestamp(article['created']).strftime('%Y-%m-%d')})</span>
        </div>
"""

html_content += """
        </div>
    </div>

    <div id="answers-tab" class="tab-content">
        <h2>回答</h2>
        <div id="answers-list" class="item-list">
"""

# Add answers
for answer in sorted(answers, key=favorite_sort_key, reverse=True):
    question_title = (
        answer["question"]["title"]
        if "question" in answer and "title" in answer["question"]
        else "Untitled"
    )
    url = f"./{answer['file_stem']}.html"
    answer_path = f"/answer/{answer['file_stem']}"
    question_id = str(answer.get("question", {}).get("id", ""))
    is_locked = question_id in locked_questions
    locked_marker = (
        ' <span title="知乎暂不支持新增和更新回答">(locked)</span>'
        if is_locked
        else ""
    )
    is_censored = censorship_data.get(answer_path, False)
    restoration = restorations_data.get(answer_path)
    link_classes = " ".join(
        name
        for name, enabled in (
            ("locked", is_locked),
            ("censored", is_censored),
            ("restored", restoration is not None),
        )
        if enabled
    )
    censored_text = " (censored)" if is_censored else ""
    restored_text = f" ({restoration['label']})" if restoration else ""

    fav_attr = "" if answer["favorite_count"] is None else str(answer["favorite_count"])
    html_content += f"""
        <div class="item" data-start="{search_starts[url]}" data-favorites="{fav_attr}" data-votes="{answer['voteup_count']}" data-created="{int(answer['created_time'])}">
            <a href="{url}" class="{link_classes}" target="_blank" rel="noopener noreferrer"><span>{escape(question_title)}</span>{censored_text}{restored_text}{locked_marker}</a>
            <span class="votes">({favorite_label(answer['favorite_count'])} · {answer['voteup_count']} 赞同)</span>
            <span class="created_time">({datetime.fromtimestamp(answer['created_time']).strftime('%Y-%m-%d')})</span>
        </div>
"""

html_content += """
        </div>
    </div>
    <script>
        (function () {
            const sortButtons = Array.from(document.querySelectorAll(".sort-btn"));
            const dirButton = document.getElementById("sort-dir-btn");
            const lists = {
                "articles-tab": { el: document.getElementById("articles-list"), items: null, appliedKey: "favorites:desc" },
                "answers-tab": { el: document.getElementById("answers-list"), items: null, appliedKey: "favorites:desc" },
            };

            const state = {
                sortBy: "favorites",
                order: "desc",
            };

            const parseItems = (entry) => {
                if (entry.items) return entry.items;
                entry.items = Array.from(entry.el.children).map((el, idx) => {
                    const favRaw = el.dataset.favorites;
                    const hasFavorites = favRaw !== undefined && favRaw !== "";
                    return {
                        el,
                        idx,
                        hasFavorites,
                        favorites: hasFavorites ? Number(favRaw) : -1,
                        votes: Number(el.dataset.votes || 0),
                        created: Number(el.dataset.created || 0),
                    };
                });
                return entry.items;
            };

            const compareItems = (a, b, sortBy, order) => {
                const factor = order === "asc" ? 1 : -1;
                if (sortBy === "favorites") {
                    if (a.hasFavorites !== b.hasFavorites) {
                        return a.hasFavorites ? -1 : 1;
                    }
                    if (a.favorites !== b.favorites) {
                        return (a.favorites - b.favorites) * factor;
                    }
                    if (a.votes !== b.votes) {
                        return (a.votes - b.votes) * factor;
                    }
                    return b.created - a.created;
                }
                if (sortBy === "votes") {
                    if (a.votes !== b.votes) {
                        return (a.votes - b.votes) * factor;
                    }
                    if (a.favorites !== b.favorites) {
                        return b.favorites - a.favorites;
                    }
                    return b.created - a.created;
                }
                if (a.created !== b.created) {
                    return (a.created - b.created) * factor;
                }
                return b.votes - a.votes;
            };

            const applySortToTab = (tabId) => {
                const entry = lists[tabId];
                if (!entry || !entry.el) return;
                const key = state.sortBy + ":" + state.order;
                if (entry.appliedKey === key) return;
                const items = parseItems(entry);
                items.sort((a, b) => compareItems(a, b, state.sortBy, state.order));
                const frag = document.createDocumentFragment();
                for (let i = 0; i < items.length; i += 1) {
                    frag.appendChild(items[i].el);
                }
                entry.el.appendChild(frag);
                entry.appliedKey = key;
            };

            const getActiveTabId = () => {
                const active = document.querySelector(".tab-content.active");
                return active ? active.id : "articles-tab";
            };

            const updateUI = () => {
                sortButtons.forEach((btn) => {
                    btn.classList.toggle("active", btn.dataset.sortBy === state.sortBy);
                });
                dirButton.textContent = state.order === "desc" ? "降序 ↓" : "升序 ↑";
            };

            const syncActiveListSort = () => {
                applySortToTab(getActiveTabId());
            };
            window.syncActiveListSort = syncActiveListSort;

            sortButtons.forEach((btn) => {
                btn.addEventListener("click", () => {
                    const nextSort = btn.dataset.sortBy;
                    if (state.sortBy === nextSort) {
                        state.order = state.order === "desc" ? "asc" : "desc";
                    } else {
                        state.sortBy = nextSort;
                    }
                    updateUI();
                    syncActiveListSort();
                });
            });

            dirButton.addEventListener("click", () => {
                state.order = state.order === "desc" ? "asc" : "desc";
                updateUI();
                syncActiveListSort();
            });

            updateUI();
        })();
    </script>
</body>
</html>
"""

# Write the HTML file
Path("html").mkdir(exist_ok=True)
asset_src = Path("assets") / "segmentit.js"
asset_dst = Path("html") / "segmentit.js"
if asset_src.exists():
    shutil.copyfile(asset_src, asset_dst)

with open("./html/index.html", "w", encoding="utf-8") as f:
    f.write(html_content)

write_theme_assets(Path("html"))

generate_on_this_day(
    articles=articles,
    answers=answers,
    censorship_data=censorship_data,
    restorations_data=restorations_data,
    locked_questions=locked_questions,
    output_dir=Path("html"),
    base_url=BASE_URL,
)

# Keep the original public data file for older clients. The homepage uses shards.
with open("./html/search-index.json", "w", encoding="utf-8") as f:
    json.dump(search_docs, f, ensure_ascii=False)


def sitemap_date(timestamp: int | float) -> str:
    return datetime.fromtimestamp(timestamp, timezone.utc).strftime("%Y-%m-%d")


def generate_sitemap(articles, answers):
    """Generate sitemap.xml file"""
    content_timestamps = [
        article.get("updated") or article["created"] for article in articles
    ] + [answer.get("updated_time") or answer["created_time"] for answer in answers]
    index_lastmod = sitemap_date(max(content_timestamps))

    sitemap_content = '<?xml version="1.0" encoding="UTF-8"?>\n'
    sitemap_content += '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'

    # Add index page
    sitemap_content += f"""  <url>
    <loc>{BASE_URL}/</loc>
    <lastmod>{index_lastmod}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>1.0</priority>
  </url>\n"""

    # Add On This Day page
    sitemap_content += f"""  <url>
    <loc>{BASE_URL}/on-this-day.html</loc>
    <lastmod>{index_lastmod}</lastmod>
    <changefreq>daily</changefreq>
    <priority>0.9</priority>
  </url>\n"""

    # Add articles
    for article in articles:
        lastmod = sitemap_date(article.get("updated") or article["created"])
        sitemap_content += f"""  <url>
    <loc>{BASE_URL}/{article['file_stem']}.html</loc>
    <lastmod>{lastmod}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.8</priority>
  </url>\n"""

    # Add answers
    for answer in answers:
        lastmod = sitemap_date(
            answer.get("updated_time") or answer["created_time"]
        )
        sitemap_content += f"""  <url>
    <loc>{BASE_URL}/{answer['file_stem']}.html</loc>
    <lastmod>{lastmod}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.8</priority>
  </url>\n"""

    sitemap_content += "</urlset>"

    # Write sitemap file
    with open("./html/sitemap.xml", "w", encoding="utf-8") as f:
        f.write(sitemap_content)


# Add after writing index.html
generate_sitemap(articles, answers)
